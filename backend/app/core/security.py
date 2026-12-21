"""Security helpers: Argon2id password hashing, opaque token hashing, TOTP MFA, secret encryption."""

from __future__ import annotations

import base64
import hashlib
import hmac
import re
import secrets
from typing import Tuple

import pyotp
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerifyMismatchError

from app.core.config import get_settings

_ph = PasswordHasher(time_cost=3, memory_cost=65536, parallelism=4)

PASSWORD_MIN_LENGTH = 8
EMAIL_REGEX = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def hash_password(password: str) -> str:
    return _ph.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return _ph.verify(password_hash, password)
    except (VerifyMismatchError, InvalidHashError):
        return False


def needs_rehash(password_hash: str) -> bool:
    return _ph.check_needs_rehash(password_hash)


def validate_password_strength(password: str) -> Tuple[bool, str]:
    if len(password) < PASSWORD_MIN_LENGTH:
        return False, f"Password must be at least {PASSWORD_MIN_LENGTH} characters long."
    if not re.search(r"[A-Za-z]", password):
        return False, "Password must contain at least one letter."
    if not re.search(r"\d", password):
        return False, "Password must contain at least one digit."
    return True, ""


def validate_email_format(email: str) -> bool:
    return bool(EMAIL_REGEX.match(email.strip()))


def generate_opaque_token(num_bytes: int = 32) -> str:
    return secrets.token_urlsafe(num_bytes)


def hash_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def constant_time_equals(a: str, b: str) -> bool:
    return hmac.compare_digest(a.encode("utf-8"), b.encode("utf-8"))


# Lightweight authenticated XOR stream encryption keyed by SECRET_KEY (for TOTP secrets at rest)
def _derive_key_bytes(context: str = "mfa") -> bytes:
    secret = get_settings().secret_key.encode("utf-8")
    return hashlib.sha256(secret + b":" + context.encode("utf-8")).digest()


def encrypt_secret(plaintext: str) -> str:
    nonce = secrets.token_bytes(16)
    key = _derive_key_bytes("mfa")
    data = plaintext.encode("utf-8")
    stream = hashlib.sha256(key + nonce).digest()
    while len(stream) < len(data):
        stream += hashlib.sha256(stream + key).digest()
    cipher = bytes(b ^ k for b, k in zip(data, stream))
    tag = hmac.new(key, nonce + cipher, hashlib.sha256).digest()[:16]
    return base64.urlsafe_b64encode(nonce + tag + cipher).decode("ascii")


def decrypt_secret(encoded: str) -> str:
    raw = base64.urlsafe_b64decode(encoded.encode("ascii"))
    nonce, tag, cipher = raw[:16], raw[16:32], raw[32:]
    key = _derive_key_bytes("mfa")
    expected_tag = hmac.new(key, nonce + cipher, hashlib.sha256).digest()[:16]
    if not hmac.compare_digest(tag, expected_tag):
        raise ValueError("Invalid secret authentication tag.")
    stream = hashlib.sha256(key + nonce).digest()
    while len(stream) < len(cipher):
        stream += hashlib.sha256(stream + key).digest()
    return bytes(b ^ k for b, k in zip(cipher, stream)).decode("utf-8")


def generate_totp_secret() -> str:
    return pyotp.random_base32()


def get_totp_uri(secret: str, email: str) -> str:
    return pyotp.TOTP(secret).provisioning_uri(name=email, issuer_name="VoxVerifyAI")


def verify_totp_code(secret: str, code: str) -> bool:
    if not code or not code.strip().isdigit():
        return False
    return pyotp.TOTP(secret).verify(code.strip(), valid_window=1)
