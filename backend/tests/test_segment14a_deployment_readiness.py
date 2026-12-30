"""Segment 14A — Production Backend Deployment Readiness & Blueprint Validation Tests."""
from pathlib import Path
import yaml

from app.core.config import Settings

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
STRONG_TEST_KEY = "prod-verification-secret-key-9f4c2a8b1e7d6035a2c4e8b0d1f3a5c7"


def test_production_database_url_normalizes_postgres_schemes() -> None:
    """Managed PG providers emit postgres:// or postgresql://; config must normalize to postgresql+psycopg://."""
    s1 = Settings(
        APP_ENV="production",
        SECRET_KEY=STRONG_TEST_KEY,
        DATABASE_URL="postgres://credora_user:str0ngPass@dpg-12345.oregon-postgres.render.com/credora?sslmode=require",
        CORS_ORIGINS="https://credora-sable-zeta.vercel.app",
    )
    assert s1.DATABASE_URL.startswith("postgresql+psycopg://")

    s2 = Settings(
        APP_ENV="production",
        SECRET_KEY=STRONG_TEST_KEY,
        DATABASE_URL="postgresql://credora_user:str0ngPass@db.internal:5432/credora",
        CORS_ORIGINS="https://credora-sable-zeta.vercel.app",
    )
    assert s2.DATABASE_URL.startswith("postgresql+psycopg://")


def test_render_blueprint_is_valid_and_production_hardened() -> None:
    """Verify render.yaml defines managed PG 16, /ready health check, controlled migrations, and zero secrets."""
    blueprint = yaml.safe_load((REPO_ROOT / "render.yaml").read_text(encoding="utf-8"))
    assert blueprint["databases"][0]["postgresMajorVersion"] == "16"

    svc = blueprint["services"][0]
    assert svc["healthCheckPath"] == "/ready"
    assert svc["preDeployCommand"] == "alembic upgrade head"
    assert svc["disk"]["mountPath"] == "/data/documents"

    env_map = {item["key"]: item for item in svc["envVars"]}
    assert env_map["APP_ENV"]["value"] == "production"
    assert env_map["DEBUG"]["value"] == "false"
    assert env_map["RUN_MIGRATIONS_ON_STARTUP"]["value"] == "false"
    assert env_map["ENABLE_API_DOCS"]["value"] == "false"
    assert env_map["CORS_ORIGINS"]["value"] == "https://credora-sable-zeta.vercel.app"
    assert env_map["SECRET_KEY"].get("generateValue") is True
    assert "value" not in env_map["SECRET_KEY"]
    assert env_map["DATABASE_URL"]["fromDatabase"]["name"] == "credora-postgres"
