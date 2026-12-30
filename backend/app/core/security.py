"""Security utilities for password hashing and JWT access token generation."""
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional, Union
import bcrypt
import jwt

from app.core.config import settings


ALLOWED_JWT_ALGORITHMS = ("HS256",)
_MAX_BCRYPT_BYTES = 72
_RESERVED_JWT_CLAIMS = frozenset({"sub", "role", "type", "iat", "nbf", "exp"})


def hash_password(password: str) -> str:
    """Hash a plaintext password securely using bcrypt with auto-generated salt.

    Args:
        password: Raw plaintext password string.

    Returns:
        str: Bcrypt-hashed password string.

    Raises:
        ValueError: If password is empty or exceeds bcrypt's 72-byte UTF-8 limit.
    """
    if not isinstance(password, str) or not password:
        raise ValueError("Password must be a non-empty string.")
    pwd_bytes = password.encode("utf-8")
    if len(pwd_bytes) > _MAX_BCRYPT_BYTES:
        raise ValueError(f"Password must not exceed {_MAX_BCRYPT_BYTES} bytes.")
    salt = bcrypt.gensalt()
    return bcrypt.hashpw(pwd_bytes, salt).decode("utf-8")


def verify_password(plain_password: str, hashed_password: Optional[str]) -> bool:
    """Verify a plaintext password against a stored bcrypt hash.

    Args:
        plain_password: Plaintext password provided during authentication.
        hashed_password: Stored bcrypt password hash string.

    Returns:
        bool: True if password matches hash, False otherwise.
    """
    if not isinstance(plain_password, str) or not isinstance(hashed_password, str):
        return False
    if not hashed_password or not plain_password:
        return False
    try:
        pwd_bytes = plain_password.encode("utf-8")
        if len(pwd_bytes) > _MAX_BCRYPT_BYTES:
            return False
        return bcrypt.checkpw(
            pwd_bytes,
            hashed_password.encode("utf-8"),
        )
    except (ValueError, TypeError, UnicodeEncodeError):
        return False


def create_access_token(
    subject: Union[str, Any],
    role: str,
    expires_delta: Optional[timedelta] = None,
    extra_claims: Optional[Dict[str, Any]] = None,
) -> str:
    """Generate a signed JWT access token containing subject, role, and expiration claims.

    Args:
        subject: Unique identifier of the authenticated user (e.g. user UUID).
        role: Primary role of the user (e.g. APPLICANT, REVIEWER, ADMIN).
        expires_delta: Optional explicit validity duration.
        extra_claims: Optional supplementary non-sensitive token claims.

    Returns:
        str: Encoded JWT access token.
    """
    algorithm = settings.JWT_ALGORITHM
    if algorithm not in ALLOWED_JWT_ALGORITHMS:
        raise ValueError(f"Unsupported JWT algorithm: {algorithm}")

    now = datetime.now(timezone.utc)
    if expires_delta:
        expire = now + expires_delta
    else:
        expire = now + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)

    payload: Dict[str, Any] = {
        "sub": str(subject),
        "role": str(role),
        "type": "access",
        "iat": int(now.timestamp()),
        "nbf": int(now.timestamp()),
        "exp": int(expire.timestamp()),
    }

    if extra_claims:
        for k, v in extra_claims.items():
            if k in _RESERVED_JWT_CLAIMS:
                raise ValueError(f"Cannot override reserved JWT claim: {k}")
            payload[k] = v

    return jwt.encode(
        payload,
        settings.SECRET_KEY,
        algorithm=algorithm,
    )


def decode_access_token(token: str) -> Dict[str, Any]:
    """Decode and validate a JWT access token.

    Verifies signature integrity, algorithm allowlist, expiration, not-before,
    issued-at, subject, and token type claim.

    Args:
        token: Raw JWT access token string.

    Returns:
        Dict[str, Any]: Decoded payload claims dictionary.

    Raises:
        jwt.PyJWTError: If the token is invalid, expired, or corrupted.
        ValueError: If token type is not 'access' or required claims are invalid.
    """
    if not isinstance(token, str) or not token.strip():
        raise ValueError("Token must be a non-empty string")

    payload = jwt.decode(
        token,
        settings.SECRET_KEY,
        algorithms=list(ALLOWED_JWT_ALGORITHMS),
        options={
            "require": ["exp", "sub", "iat", "nbf"],
            "verify_signature": True,
            "verify_exp": True,
            "verify_nbf": True,
            "verify_iat": True,
        },
    )

    if payload.get("type") != "access":
        raise ValueError("Invalid token type: expected access token")

    sub = payload.get("sub")
    if not isinstance(sub, str) or not sub.strip():
        raise ValueError("Token subject claim is missing or invalid")

    role = payload.get("role")
    if role is not None and not isinstance(role, str):
        raise ValueError("Token role claim must be a string")

    return payload
