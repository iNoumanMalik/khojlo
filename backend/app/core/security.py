import hashlib
import hmac
from datetime import datetime, timedelta, timezone
from typing import Any

import bcrypt
from google.auth.transport import requests as google_requests
from google.oauth2 import id_token as google_id_token
from jose import JWTError, jwt

from app.core.config import settings

ACCESS_TOKEN = "access"
REFRESH_TOKEN = "refresh"
PASSWORD_RESET_TOKEN = "password_reset"

# bcrypt only considers the first 72 bytes of the password.
_MAX_BCRYPT_BYTES = 72

_google_request = google_requests.Request()


def _to_bytes(password: str) -> bytes:
    return password.encode("utf-8")[:_MAX_BCRYPT_BYTES]


def hash_password(password: str) -> str:
    return bcrypt.hashpw(_to_bytes(password), bcrypt.gensalt()).decode("utf-8")


def verify_password(plain: str, hashed: str | None) -> bool:
    if not hashed:
        return False
    try:
        return bcrypt.checkpw(_to_bytes(plain), hashed.encode("utf-8"))
    except (ValueError, TypeError):
        return False


def verify_google_id_token(token: str) -> dict[str, Any] | None:
    """Verifies a Google-issued ID token and returns its claims, or None if invalid."""
    if not settings.GOOGLE_WEB_CLIENT_ID:
        return None
    try:
        claims = google_id_token.verify_oauth2_token(
            token, _google_request, audience=settings.GOOGLE_WEB_CLIENT_ID
        )
    except ValueError:
        return None
    if claims.get("iss") not in ("accounts.google.com", "https://accounts.google.com"):
        return None
    return claims


def _create_token(subject: str | int, token_type: str, expires: timedelta,
                  stamp: str = "") -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(subject),
        "type": token_type,
        "pw": stamp,
        "iat": now,
        "exp": now + expires,
    }
    return jwt.encode(payload, settings.SECRET_KEY, algorithm=settings.ALGORITHM)


def password_stamp(hashed_password: str | None) -> str:
    """A short fingerprint of the account's password hash, carried in every token (B05).
    A new password changes it, so tokens issued before the change stop working: old
    devices are signed out, and a reset token works only once."""
    # Keyed with SECRET_KEY: tokens are readable, so the fingerprint shouldn't be bare.
    return hmac.new(settings.SECRET_KEY.encode(), (hashed_password or "").encode(),
                    hashlib.sha256).hexdigest()[:16]


def stamp_matches(payload: dict[str, Any], hashed_password: str | None) -> bool:
    return hmac.compare_digest(str(payload.get("pw", "")), password_stamp(hashed_password))


def create_access_token(subject: str | int, stamp: str = "") -> str:
    return _create_token(
        subject, ACCESS_TOKEN, timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES), stamp
    )


def create_refresh_token(subject: str | int, stamp: str = "") -> str:
    return _create_token(
        subject, REFRESH_TOKEN, timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS), stamp
    )


def create_password_reset_token(subject: str | int, stamp: str = "") -> str:
    return _create_token(
        subject,
        PASSWORD_RESET_TOKEN,
        timedelta(minutes=settings.PASSWORD_RESET_TOKEN_EXPIRE_MINUTES),
        stamp,
    )


def decode_token(token: str) -> dict[str, Any] | None:
    try:
        return jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
    except JWTError:
        return None
