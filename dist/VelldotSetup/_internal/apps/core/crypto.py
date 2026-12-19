"""Encryption helpers for credentials stored in the database.

Keys are derived from ``SORA_SECRET_ENCRYPTION_KEY`` when supplied, otherwise
from Django's ``SECRET_KEY``. Values written through :func:`encrypt_secret`
carry an ``enc:v1:`` prefix so legacy plaintext rows keep working and can be
migrated gradually by re-saving them.
"""

from __future__ import annotations

import base64
import hashlib
import hmac

from cryptography.fernet import Fernet, InvalidToken
from django.conf import settings

PREFIX = "enc:v1:"
SESSION_ID_PREFIX = "sid:v1:"


def _key_material() -> str:
    return getattr(settings, "SORA_SECRET_ENCRYPTION_KEY", "") or settings.SECRET_KEY


def _fernet() -> Fernet:
    digest = hashlib.sha256(
        f"sora-secret-store::{_key_material()}".encode("utf-8")
    ).digest()
    return Fernet(base64.urlsafe_b64encode(digest))


def encrypt_secret(value: str) -> str:
    value = value or ""
    if not value or value.startswith(PREFIX):
        return value
    return PREFIX + _fernet().encrypt(value.encode("utf-8")).decode("ascii")


def decrypt_secret(value: str) -> str:
    value = value or ""
    if not value.startswith(PREFIX):
        return value
    try:
        return _fernet().decrypt(value[len(PREFIX):].encode("ascii")).decode("utf-8")
    except (InvalidToken, ValueError):
        return ""


def is_encrypted(value: str) -> bool:
    return bool(value) and value.startswith(PREFIX)


def hash_session_key(value: str) -> str:
    """Return a stable, keyed digest for correlating activity heartbeats.

    Session keys must not be retained in plaintext. Unlike Fernet, HMAC is
    deterministic so the same authenticated session can find its prior row.
    """
    value = value or ""
    if not value or value.startswith(SESSION_ID_PREFIX):
        return value
    key = hashlib.sha256(
        f"sora-session-id::{_key_material()}".encode("utf-8")
    ).digest()
    digest = hmac.new(key, value.encode("utf-8"), hashlib.sha256).hexdigest()
    return SESSION_ID_PREFIX + digest
