"""Password hashing and login tokens."""
import hashlib
import hmac
import os
from datetime import datetime, timedelta, timezone

import jwt

from .config import settings


def _scrypt(password: str, salt: bytes) -> bytes:
    return hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1)


def hash_password(password: str) -> str:
    salt = os.urandom(16)
    return f"{salt.hex()}${_scrypt(password, salt).hex()}"


def verify_password(password: str, stored: str) -> bool:
    salt_hex, digest_hex = stored.split("$")
    return hmac.compare_digest(_scrypt(password, bytes.fromhex(salt_hex)).hex(), digest_hex)


RESET_MINUTES = 30


def create_token(user_id: int, version: int, use: str = "login") -> str:
    """`use` keeps a password reset link from working as a login, and the other way round."""
    lifetime = (timedelta(minutes=RESET_MINUTES) if use == "reset"
                else timedelta(hours=settings.access_token_hours))
    claims = {"sub": str(user_id), "ver": version, "use": use,
              "exp": datetime.now(timezone.utc) + lifetime}
    return jwt.encode(claims, settings.secret_key, algorithm="HS256")


def read_token(token: str, use: str = "login") -> tuple[int, int] | None:
    """Returns (user id, token version), or None if the token is invalid or expired."""
    try:
        claims = jwt.decode(token, settings.secret_key, algorithms=["HS256"])
        if claims.get("use", "login") != use:
            return None
        return int(claims["sub"]), int(claims.get("ver", 0))
    except (jwt.InvalidTokenError, KeyError, TypeError, ValueError):
        return None
