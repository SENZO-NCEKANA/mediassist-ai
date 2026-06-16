"""Tests for at-rest encryption."""

from __future__ import annotations

import pytest
from cryptography.fernet import Fernet, InvalidToken

from mediassist.config import Settings
from mediassist.db.crypto import Crypto


def _crypto() -> Crypto:
    return Crypto(Fernet.generate_key().decode())


def test_round_trip_bytes() -> None:
    c = _crypto()
    token = c.encrypt(b"phi data")
    assert token != b"phi data"
    assert c.decrypt(token) == b"phi data"


def test_round_trip_text() -> None:
    c = _crypto()
    assert c.decrypt_text(c.encrypt_text("Jane Roe MRN 1")) == "Jane Roe MRN 1"


def test_ciphertext_hides_plaintext() -> None:
    c = _crypto()
    token = c.encrypt_text("Patient John Doe")
    assert b"John Doe" not in token


def test_tamper_is_detected() -> None:
    c = _crypto()
    token = bytearray(c.encrypt(b"x"))
    token[-1] ^= 0x01
    with pytest.raises(InvalidToken):
        c.decrypt(bytes(token))


def test_from_settings_generates_ephemeral_key() -> None:
    c = Crypto.from_settings(Settings(encryption_key=None))
    assert c.decrypt(c.encrypt(b"x")) == b"x"
