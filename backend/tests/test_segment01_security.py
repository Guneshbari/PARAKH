"""Segment 01 security regression tests (JWT, bcrypt, config, RBAC, consent, redaction).

Runs standalone without importing app.main (no python-multipart dependency required).
"""
from datetime import datetime, timedelta, timezone
from decimal import Decimal
import uuid
from unittest.mock import MagicMock, patch

from fastapi import HTTPException
import jwt
from pydantic import ValidationError as PydanticValidationError
import pytest

from app.core.config import Settings, settings
from app.core.security import (
    ALLOWED_JWT_ALGORITHMS,
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)
from app.models.student import (
    EvidenceProvenance,
    FundingFrequency,
    FundingSourceType,
    StudentFundingRecord,
    VerificationStatus,
)
from app.models.user import User, UserRole
from app.schemas.applicant import ApplicantProfileCreate
from app.schemas.application import ApplicationCreate
from app.schemas.financial_signal import FinancialSignalCreate
from app.schemas.student import StudentFundingRecordUpdate
from app.schemas.user import UserCreate, UserUpdate
from app.services.student import StudentService


# ---------------------------------------------------------------------------
# 1. Password Security (bcrypt 72-byte limit & malformed hashes)
# ---------------------------------------------------------------------------

class TestPasswordHardening:
    def test_hash_and_verify_valid_password(self):
        pw = "Str0ngPassw0rd!2026"
        hashed = hash_password(pw)
        assert hashed != pw
        assert hashed.startswith(("$2b$", "$2a$"))
        assert verify_password(pw, hashed) is True
        assert verify_password("WrongPassword!", hashed) is False

    def test_hash_rejects_empty_and_over_72_bytes(self):
        with pytest.raises(ValueError, match="non-empty"):
            hash_password("")
        with pytest.raises(ValueError, match="72 bytes"):
            hash_password("A" * 73)
        # Multi-byte UTF-8 characters (>72 bytes even if <72 chars)
        with pytest.raises(ValueError, match="72 bytes"):
            hash_password("é" * 37)  # 74 UTF-8 bytes

    def test_verify_rejects_over_72_bytes_and_malformed_hashes(self):
        hashed = hash_password("ValidPass123!")
        assert verify_password("A" * 73, hashed) is False
        assert verify_password("ValidPass123!", "not-a-valid-bcrypt-hash") is False
        assert verify_password("ValidPass123!", None) is False
        assert verify_password(None, hashed) is False  # type: ignore[arg-type]

    def test_user_schemas_reject_over_72_byte_passwords(self):
        with pytest.raises(PydanticValidationError):
            UserCreate(email="test@example.com", password="é" * 37)
        with pytest.raises(PydanticValidationError):
            UserUpdate(password="B" * 73)


# ---------------------------------------------------------------------------
# 2. JWT Security (algorithm allowlist, claims, reserved overrides, expiry)
# ---------------------------------------------------------------------------

class TestJWTHardening:
    def test_allowed_algorithms_is_hs256_only(self):
        assert ALLOWED_JWT_ALGORITHMS == ("HS256",)

    def test_valid_token_round_trip(self):
        uid = str(uuid.uuid4())
        tok = create_access_token(subject=uid, role=UserRole.APPLICANT.value)
        payload = decode_access_token(tok)
        assert payload["sub"] == uid
        assert payload["role"] == "APPLICANT"
        assert payload["type"] == "access"
        assert "nbf" in payload and "iat" in payload and "exp" in payload

    def test_rejects_expired_token(self):
        tok = create_access_token(
            subject=str(uuid.uuid4()),
            role="APPLICANT",
            expires_delta=timedelta(seconds=-5),
        )
        with pytest.raises(jwt.ExpiredSignatureError):
            decode_access_token(tok)

    def test_rejects_wrong_signing_key(self):
        now = datetime.now(timezone.utc)
        tok = jwt.encode(
            {
                "sub": str(uuid.uuid4()),
                "role": "ADMIN",
                "type": "access",
                "iat": int(now.timestamp()),
                "nbf": int(now.timestamp()),
                "exp": int((now + timedelta(minutes=10)).timestamp()),
            },
            "wrong-signing-key-not-the-real-secret",
            algorithm="HS256",
        )
        with pytest.raises(jwt.InvalidSignatureError):
            decode_access_token(tok)

    def test_rejects_alg_none_and_hs512(self):
        now = datetime.now(timezone.utc)
        claims = {
            "sub": str(uuid.uuid4()),
            "role": "ADMIN",
            "type": "access",
            "iat": int(now.timestamp()),
            "nbf": int(now.timestamp()),
            "exp": int((now + timedelta(minutes=10)).timestamp()),
        }
        none_tok = jwt.encode(claims, "", algorithm="none")
        with pytest.raises(jwt.InvalidAlgorithmError):
            decode_access_token(none_tok)

        hs512_tok = jwt.encode(claims, settings.SECRET_KEY, algorithm="HS512")
        with pytest.raises(jwt.InvalidAlgorithmError):
            decode_access_token(hs512_tok)

    def test_rejects_missing_nbf_and_wrong_type(self):
        now = datetime.now(timezone.utc)
        no_nbf = jwt.encode(
            {
                "sub": str(uuid.uuid4()),
                "type": "access",
                "iat": int(now.timestamp()),
                "exp": int((now + timedelta(minutes=10)).timestamp()),
            },
            settings.SECRET_KEY,
            algorithm="HS256",
        )
        with pytest.raises(jwt.MissingRequiredClaimError):
            decode_access_token(no_nbf)

        wrong_type = create_access_token(
            subject=str(uuid.uuid4()),
            role="APPLICANT",
        )
        decoded = jwt.decode(wrong_type, settings.SECRET_KEY, algorithms=["HS256"])
        decoded["type"] = "refresh"
        refresh_tok = jwt.encode(decoded, settings.SECRET_KEY, algorithm="HS256")
        with pytest.raises(ValueError, match="Invalid token type"):
            decode_access_token(refresh_tok)

    def test_rejects_reserved_claim_override(self):
        with pytest.raises(ValueError, match="reserved JWT claim"):
            create_access_token(
                subject=str(uuid.uuid4()),
                role="APPLICANT",
                extra_claims={"role": "ADMIN"},
            )


# ---------------------------------------------------------------------------
# 3. Production Configuration Validation (SEC-01, SEC-04)
# ---------------------------------------------------------------------------

class TestConfigSecurity:
    def test_production_rejects_weak_secret(self):
        with pytest.raises(PydanticValidationError, match="SECRET_KEY"):
            Settings(
                APP_ENV="production",
                SECRET_KEY="short-weak-key",
                DATABASE_URL="postgresql+psycopg://produser:Str0ngDbPass!@db.internal:5432/credora",
            )

    def test_production_rejects_missing_or_dev_db_url(self):
        strong = "aB3$dE5!fG7@hI9#jK1%lM3^nO5&pQ7*rS9"
        with pytest.raises(PydanticValidationError, match="DATABASE_URL"):
            Settings(APP_ENV="production", SECRET_KEY=strong, DATABASE_URL="")
        with pytest.raises(PydanticValidationError, match="DATABASE_URL"):
            Settings(
                APP_ENV="production",
                SECRET_KEY=strong,
                DATABASE_URL="postgresql+psycopg://parakh:parakh_password@localhost:5432/parakh",
            )

    def test_production_rejects_debug_true_and_wildcard_cors(self):
        strong = "aB3$dE5!fG7@hI9#jK1%lM3^nO5&pQ7*rS9"
        db_url = "postgresql+psycopg://produser:Str0ngDbPass!@db.internal:5432/credora"
        with pytest.raises(PydanticValidationError, match="DEBUG"):
            Settings(APP_ENV="production", DEBUG=True, SECRET_KEY=strong, DATABASE_URL=db_url)
        with pytest.raises(PydanticValidationError, match="CORS_ORIGINS"):
            Settings(APP_ENV="production", CORS_ORIGINS="*", SECRET_KEY=strong, DATABASE_URL=db_url)

    def test_rejects_non_hs256_algorithm(self):
        with pytest.raises(PydanticValidationError, match="HS256"):
            Settings(APP_ENV="development", JWT_ALGORITHM="none")

    def test_production_accepts_strong_config(self):
        s = Settings(
            APP_ENV="production",
            DEBUG=False,
            SECRET_KEY="aB3$dE5!fG7@hI9#jK1%lM3^nO5&pQ7*rS9",
            DATABASE_URL="postgresql+psycopg://produser:Str0ngDbPass!@db.internal:5432/credora",
            CORS_ORIGINS="https://credora-sable-zeta.vercel.app",
        )
        assert s.get_cors_origins() == ["https://credora-sable-zeta.vercel.app"]


# ---------------------------------------------------------------------------
# 4. RBAC & Privilege Escalation Prevention (SEC-02, BE-05)
# ---------------------------------------------------------------------------

class TestRBACHardening:
    def test_create_admin_rejects_stale_jwt_for_deactivated_or_demoted_admin(self):
        pytest.importorskip("multipart")
        from app.api.v1 import users as users_router

        admin_id = uuid.uuid4()
        stale_tok = create_access_token(subject=str(admin_id), role=UserRole.ADMIN.value)
        user_service = MagicMock()
        user_service.db = MagicMock()

        # Case 1: user deactivated in DB
        user_service.user_repo.get_by_id.return_value = User(
            id=admin_id, email="a@example.com", role=UserRole.ADMIN, is_active=False
        )
        with pytest.raises(HTTPException) as exc:
            users_router.create_user(
                user_in=UserCreate(email="newadmin@example.com", password="Password123!", role=UserRole.ADMIN),
                token=stale_tok,
                user_service=user_service,
            )
        assert exc.value.status_code == 403

        # Case 2: user demoted to APPLICANT in DB
        user_service.user_repo.get_by_id.return_value = User(
            id=admin_id, email="a@example.com", role=UserRole.APPLICANT, is_active=True
        )
        with pytest.raises(HTTPException) as exc2:
            users_router.create_user(
                user_in=UserCreate(email="newrev@example.com", password="Password123!", role=UserRole.REVIEWER),
                token=stale_tok,
                user_service=user_service,
            )
        assert exc2.value.status_code == 403

    def test_non_admin_cannot_toggle_is_active(self):
        pytest.importorskip("multipart")
        from app.api.v1 import users as users_router

        uid = uuid.uuid4()
        applicant = User(id=uid, email="u@example.com", role=UserRole.APPLICANT, is_active=True)
        with pytest.raises(HTTPException) as exc:
            users_router.update_user(
                user_id=uid,
                user_update=UserUpdate(is_active=False),
                current_user=applicant,
                user_service=MagicMock(),
            )
        assert exc.value.status_code == 403

    def test_reviewer_cannot_create_profile_or_application_for_other_user(self):
        pytest.importorskip("multipart")
        from app.api.v1 import applicants as applicants_router
        from app.api.v1 import applications as applications_router

        reviewer = User(id=uuid.uuid4(), email="r@example.com", role=UserRole.REVIEWER, is_active=True)
        other_user_id = uuid.uuid4()

        with pytest.raises(HTTPException) as exc1:
            applicants_router.create_applicant_profile(
                profile_in=ApplicantProfileCreate(user_id=other_user_id, gig_work_type="DELIVERY"),
                user_id=None,
                current_user=reviewer,
                applicant_service=MagicMock(),
            )
        assert exc1.value.status_code == 403

        app_service = MagicMock()
        app_service.db = MagicMock()
        with patch("app.api.v1.applications.ApplicantService") as mock_ap_cls:
            mock_profile = MagicMock()
            mock_profile.user_id = other_user_id
            mock_ap_cls.return_value.get_profile.return_value = mock_profile
            with pytest.raises(HTTPException) as exc2:
                applications_router.create_application(
                    application_in=ApplicationCreate(
                        applicant_profile_id=uuid.uuid4(),
                        requested_loan_amount=Decimal("25000.00"),
                    ),
                    current_user=reviewer,
                    application_service=app_service,
                )
            assert exc2.value.status_code == 403


# ---------------------------------------------------------------------------
# 5. DPDP Consent Enforcement in Production (DPDP-01)
# ---------------------------------------------------------------------------

class TestProductionConsentEnforcement:
    def test_assess_blocks_consent_bypass_in_production(self):
        pytest.importorskip("multipart")
        from app.api.v1 import assessments as assessments_router

        app_id = uuid.uuid4()
        admin = User(id=uuid.uuid4(), email="admin@example.com", role=UserRole.ADMIN, is_active=True)
        svc = MagicMock()
        svc.db = MagicMock()

        with patch.object(settings, "APP_ENV", "production"):
            with pytest.raises(HTTPException) as exc:
                assessments_router.assess_application(
                    application_id=app_id,
                    model_version_id=None,
                    enforce_consent=False,
                    require_consent=None,
                    current_user=admin,
                    assessment_service=svc,
                )
            assert exc.value.status_code == 403

    def test_financial_signals_blocks_consent_bypass_in_production(self):
        pytest.importorskip("multipart")
        from app.api.v1 import financial_signals as financial_signals_router

        app_id = uuid.uuid4()
        admin = User(id=uuid.uuid4(), email="admin@example.com", role=UserRole.ADMIN, is_active=True)
        svc = MagicMock()
        svc.db = MagicMock()
        payload = FinancialSignalCreate(source="PLATFORM", average_income=Decimal("15000.00"))

        with patch.object(settings, "APP_ENV", "production"):
            with pytest.raises(HTTPException) as exc:
                financial_signals_router.create_financial_signal(
                    application_id=app_id,
                    signal_in=payload,
                    enforce_consent=False,
                    require_consent=None,
                    current_user=admin,
                    signal_service=svc,
                )
            assert exc.value.status_code == 403


# ---------------------------------------------------------------------------
# 6. Reviewer Notes Redaction & Invalidation (ST-03)
# ---------------------------------------------------------------------------

class TestStudentReviewerNotesRedaction:
    def test_invalidate_verification_clears_reviewer_notes(self):
        rec = StudentFundingRecord(
            student_profile_id=uuid.uuid4(),
            source_type=FundingSourceType.SCHOLARSHIP,
            provider_or_source="State Merit",
            amount=Decimal("10000.00"),
            frequency=FundingFrequency.MONTHLY,
            evidence_provenance=EvidenceProvenance.INDEPENDENTLY_VERIFIED,
            verification_status=VerificationStatus.VERIFIED,
            reviewer_notes="Internal underwriting note — confidential",
        )
        service = StudentService(db=MagicMock())
        was_verified = service._invalidate_verification(rec, {"amount": Decimal("12000.00")})
        assert was_verified is True
        assert rec.verification_status == VerificationStatus.UNVERIFIED
        assert rec.reviewer_notes is None
        assert rec.evidence_provenance == EvidenceProvenance.SELF_DECLARED

    def test_patch_funding_redacts_reviewer_notes_for_applicant(self):
        pytest.importorskip("multipart")
        from app.api.v1 import students as students_router

        now = datetime.now(timezone.utc)
        rec_id = uuid.uuid4()
        sp_id = uuid.uuid4()
        uid = uuid.uuid4()
        applicant = User(id=uid, email="s@example.com", role=UserRole.APPLICANT, is_active=True)

        fake_rec = StudentFundingRecord(
            id=rec_id,
            student_profile_id=sp_id,
            source_type=FundingSourceType.SCHOLARSHIP,
            provider_or_source="Merit",
            amount=Decimal("10000.00"),
            frequency=FundingFrequency.MONTHLY,
            payment_status="ACTIVE",
            is_active=True,
            evidence_provenance=EvidenceProvenance.SELF_DECLARED,
            verification_status=VerificationStatus.UNVERIFIED,
            reviewer_notes="Confidential internal reviewer comment",
            created_at=now,
            updated_at=now,
        )
        student_service = MagicMock()
        student_service.db.query.return_value.filter.return_value.first.return_value = fake_rec
        student_service.get_student_profile.return_value = MagicMock(id=sp_id, applicant_profile_id=uuid.uuid4())
        student_service.get_applicant_profile.return_value = MagicMock(user_id=uid)
        student_service.update_funding_record.return_value = fake_rec

        resp = students_router.update_funding_record(
            record_id=rec_id,
            payload=StudentFundingRecordUpdate(provider_or_source="Merit Updated"),
            current_user=applicant,
            student_service=student_service,
        )
        assert resp.reviewer_notes is None
