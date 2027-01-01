"""Segment 09 deployment, configuration, readiness, and container hardening tests."""
from pathlib import Path
import re
import pytest
from pydantic import ValidationError

from app.core.config import Settings

REPO_ROOT = Path(__file__).resolve().parents[2]


class TestProductionDeploymentConfig:
    """Ensure unsafe production defaults and SQLite fallbacks are rejected."""

    STRONG_SECRET = "x9K!mQ7pL2vR8nW4zT6yB1cF5hJ3dG0s"
    VALID_PROD_DB = "postgresql+psycopg://credora_app:s3cr3tP@ssw0rd@db.internal:5432/credora"

    def test_rejects_sqlite_url_in_production(self):
        with pytest.raises(ValidationError, match="must not use SQLite"):
            Settings(
                APP_ENV="production",
                SECRET_KEY=self.STRONG_SECRET,
                DATABASE_URL="sqlite:///tmp/prod.db",
            )

    def test_rejects_sqlite_memory_url_in_production(self):
        with pytest.raises(ValidationError, match="must not use SQLite"):
            Settings(
                APP_ENV="production",
                SECRET_KEY=self.STRONG_SECRET,
                DATABASE_URL="sqlite:///:memory:",
            )

    def test_allows_sqlite_in_development(self):
        s = Settings(
            APP_ENV="development",
            DATABASE_URL="sqlite:///:memory:",
        )
        assert s.DATABASE_URL == "sqlite:///:memory:"

    def test_rejects_wildcard_cors_in_production(self):
        with pytest.raises(ValidationError, match="must not contain '\\*'"):
            Settings(
                APP_ENV="production",
                SECRET_KEY=self.STRONG_SECRET,
                DATABASE_URL=self.VALID_PROD_DB,
                CORS_ORIGINS="*",
            )


class TestContainerAndReadinessContracts:
    """Static checks for Dockerfiles, Compose, Alembic head, and /ready endpoint."""

    def test_docker_compose_declares_upload_dir_cors_and_ready_probe(self):
        compose = (REPO_ROOT / "docker-compose.yml").read_text(encoding="utf-8")
        assert "UPLOAD_DIR: /data/documents" in compose
        assert "CORS_ORIGINS:" in compose
        assert "http://localhost:8000/ready" in compose

    def test_backend_dockerfile_uses_non_root_user_and_ready_probe(self):
        dockerfile = (REPO_ROOT / "backend" / "Dockerfile").read_text(encoding="utf-8")
        assert "adduser --system --ingroup appgroup appuser" in dockerfile
        assert "USER appuser" in dockerfile
        assert "/data/documents" in dockerfile
        assert "http://localhost:{port}/ready" in dockerfile or "http://localhost:8000/ready" in dockerfile

    def test_frontend_dockerfile_uses_non_root_user(self):
        dockerfile = (REPO_ROOT / "frontend" / "Dockerfile").read_text(encoding="utf-8")
        assert "adduser -S nextjs -G nextjs" in dockerfile
        assert "--chown=nextjs:nextjs" in dockerfile
        assert "USER nextjs" in dockerfile

    def test_main_defines_lightweight_health_and_db_readiness_endpoints(self):
        main_src = (REPO_ROOT / "backend" / "app" / "main.py").read_text(encoding="utf-8")
        assert '@app.get("/health"' in main_src
        assert '@app.get("/ready"' in main_src
        assert 'SELECT 1' in main_src
        assert "HTTP_503_SERVICE_UNAVAILABLE" in main_src

    def test_alembic_graph_has_single_head(self):
        versions_dir = REPO_ROOT / "backend" / "alembic" / "versions"
        revs = set()
        downs = set()
        for path in versions_dir.glob("*.py"):
            content = path.read_text(encoding="utf-8")
            rm = re.search(r"^revision\s*(?::\s*str)?\s*=\s*['\"]([^'\"]+)", content, re.M)
            dm = re.search(r"^down_revision\s*(?::[^=]+)?=\s*(.+)$", content, re.M)
            if rm:
                revs.add(rm.group(1))
            if dm:
                for d in re.findall(r"['\"]([a-f0-9]{12})['\"]", dm.group(1)):
                    downs.add(d)
        heads = sorted(revs - downs)
        assert heads == ["b8c9d0e1f2a3"]


def test_live_readiness_endpoint_returns_200_and_503():
    """Verify /ready runtime behavior when FastAPI TestClient dependencies are installed."""
    pytest.importorskip("multipart")
    from unittest.mock import MagicMock, patch
    from fastapi.testclient import TestClient
    from app.main import app

    client = TestClient(app)
    r_health = client.get("/health")
    assert r_health.status_code == 200
    assert r_health.json() == {"status": "healthy"}

    ok_session = MagicMock()
    ok_session.__enter__.return_value = ok_session
    with patch("app.main.SessionLocal", return_value=ok_session):
        r_ok = client.get("/ready")
        assert r_ok.status_code == 200
        assert r_ok.json() == {"status": "ready", "database": "connected"}

    bad_session = MagicMock()
    bad_session.__enter__.return_value = bad_session
    bad_session.execute.side_effect = RuntimeError("db down")
    with patch("app.main.SessionLocal", return_value=bad_session):
        r_fail = client.get("/ready")
        assert r_fail.status_code == 503
        assert r_fail.json() == {"status": "not_ready", "database": "unavailable"}
