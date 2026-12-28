"""
Encryption for stored passwords and notes.

Uses PASSWORD_MANAGER_KEY when set, otherwise a key derived from SECRET_KEY.
Each value records which key encrypted it, so adding PASSWORD_MANAGER_KEY
later does not break values saved before.
"""

import base64
import hashlib

from cryptography.fernet import Fernet, InvalidToken
from django.conf import settings

DEDICATED = "pm1"
DERIVED = "sk1"


class DecryptionError(Exception):
    pass


def _fernet(secret, label):
    digest = hashlib.sha256(f"password_manager:{label}:{secret}".encode()).digest()
    return Fernet(base64.urlsafe_b64encode(digest))


def _keys():
    keys = {DERIVED: _fernet(settings.SECRET_KEY, DERIVED)}
    dedicated = getattr(settings, "PASSWORD_MANAGER_KEY", "")
    if dedicated:
        keys[DEDICATED] = _fernet(dedicated, DEDICATED)
    return keys


def encrypt(value):
    if not value:
        return ""
    keys = _keys()
    version = DEDICATED if DEDICATED in keys else DERIVED
    token = keys[version].encrypt(value.encode()).decode()
    return f"{version}:{token}"


def decrypt(value):
    if not value:
        return ""
    version, _, token = value.partition(":")
    key = _keys().get(version)
    if key is None:
        raise DecryptionError("Encryption key is not available.")
    try:
        return key.decrypt(token.encode()).decode()
    except InvalidToken as exc:
        raise DecryptionError("Stored value could not be decrypted.") from exc
