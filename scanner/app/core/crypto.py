"""Cryptographic helpers for encrypting scan artifacts and sensitive DB fields at rest."""

from __future__ import annotations

import base64
import hashlib
import os
from typing import Any

from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from sqlalchemy import Text, TypeDecorator

from app.core.config import get_settings

_FILE_MAGIC = b"DPDPENC1"
_TEXT_PREFIX = "enc:v1:"
_NONCE_LEN = 12
_TAG_LEN = 16


def _derive_aes_key(secret: str | None = None) -> bytes:
    raw_secret = secret or get_settings().effective_encryption_secret
    return hashlib.sha256(raw_secret.encode("utf-8")).digest()


def _b64u_encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _b64u_decode(encoded: str) -> bytes:
    padding = "=" * (-len(encoded) % 4)
    return base64.urlsafe_b64decode(encoded + padding)


def encrypt_bytes(plaintext: bytes, secret: str | None = None) -> bytes:
    """Encrypt raw bytes using AES-256-GCM with an authenticated DPDPENC1 envelope."""
    if plaintext.startswith(_FILE_MAGIC):
        return plaintext
    key = _derive_aes_key(secret)
    nonce = os.urandom(_NONCE_LEN)
    # cryptography's AESGCM returns ciphertext || 16-byte tag
    ct_and_tag = AESGCM(key).encrypt(nonce, plaintext, None)
    ciphertext, tag = ct_and_tag[:-_TAG_LEN], ct_and_tag[-_TAG_LEN:]
    # Layout matches Node.js crypto: MAGIC(8) | NONCE(12) | TAG(16) | CIPHERTEXT
    return _FILE_MAGIC + nonce + tag + ciphertext


def decrypt_bytes(payload: bytes, secret: str | None = None) -> bytes:
    """Decrypt DPDPENC1 AES-256-GCM bytes; returns unprefixed legacy bytes as-is."""
    if not payload.startswith(_FILE_MAGIC):
        return payload
    min_len = len(_FILE_MAGIC) + _NONCE_LEN + _TAG_LEN
    if len(payload) < min_len:
        raise ValueError("Corrupted encrypted storage artifact.")
    nonce_start = len(_FILE_MAGIC)
    tag_start = nonce_start + _NONCE_LEN
    ct_start = tag_start + _TAG_LEN
    nonce = payload[nonce_start:tag_start]
    tag = payload[tag_start:ct_start]
    ciphertext = payload[ct_start:]
    key = _derive_aes_key(secret)
    return AESGCM(key).decrypt(nonce, ciphertext + tag, None)


def encrypt_text(value: str | None, secret: str | None = None) -> str | None:
    """Encrypt sensitive text using AES-256-GCM (idempotent if already encrypted)."""
    if value is None:
        return None
    if value.startswith(_TEXT_PREFIX):
        return value
    key = _derive_aes_key(secret)
    nonce = os.urandom(_NONCE_LEN)
    ct_and_tag = AESGCM(key).encrypt(nonce, value.encode("utf-8"), None)
    ciphertext, tag = ct_and_tag[:-_TAG_LEN], ct_and_tag[-_TAG_LEN:]
    return f"{_TEXT_PREFIX}{_b64u_encode(nonce)}:{_b64u_encode(tag)}:{_b64u_encode(ciphertext)}"


def decrypt_text(value: str | None, secret: str | None = None) -> str | None:
    """Decrypt enc:v1: ciphertext; returns unprefixed legacy plaintext unchanged."""
    if value is None or not value.startswith(_TEXT_PREFIX):
        return value
    parts = value[len(_TEXT_PREFIX) :].split(":")
    if len(parts) != 3:
        raise ValueError("Invalid encrypted field format.")
    nonce = _b64u_decode(parts[0])
    tag = _b64u_decode(parts[1])
    ciphertext = _b64u_decode(parts[2])
    key = _derive_aes_key(secret)
    plaintext = AESGCM(key).decrypt(nonce, ciphertext + tag, None)
    return plaintext.decode("utf-8")


class EncryptedText(TypeDecorator[str]):
    """SQLAlchemy column type that transparently encrypts/decrypts sensitive text at rest."""

    impl = Text
    cache_ok = True

    def process_bind_param(self, value: str | None, dialect: Any) -> str | None:
        return encrypt_text(value)

    def process_result_value(self, value: str | None, dialect: Any) -> str | None:
        return decrypt_text(value)
