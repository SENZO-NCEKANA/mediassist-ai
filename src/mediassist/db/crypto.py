"""At-rest encryption for PHI-bearing records (Fernet / AES-128-CBC + HMAC).

Source documents and generated drafts are encrypted before they touch the
database. The audit trail is PHI-free by design but is also encrypted at rest to
satisfy the security requirements.
"""

from __future__ import annotations

import logging

from cryptography.fernet import Fernet

from mediassist.config import Settings, get_settings

logger = logging.getLogger(__name__)


class Crypto:
    """Symmetric encrypt/decrypt over bytes using a Fernet key."""

    def __init__(self, key: str) -> None:
        self._fernet = Fernet(key.encode() if isinstance(key, str) else key)

    @classmethod
    def from_settings(cls, settings: Settings | None = None) -> Crypto:
        settings = settings or get_settings()
        key = settings.encryption_key
        if not key:
            # Dev convenience: generate an ephemeral key. Data will NOT be
            # readable across restarts. Production MUST set MEDIASSIST_ENCRYPTION_KEY.
            key = Fernet.generate_key().decode()
            logger.warning(
                "MEDIASSIST_ENCRYPTION_KEY not set — using an EPHEMERAL key. "
                "Stored data will be unreadable after restart. Set a persistent "
                "key for any real use."
            )
        return cls(key)

    def encrypt(self, data: bytes) -> bytes:
        return self._fernet.encrypt(data)

    def decrypt(self, token: bytes) -> bytes:
        return self._fernet.decrypt(token)

    def encrypt_text(self, text: str) -> bytes:
        return self.encrypt(text.encode("utf-8"))

    def decrypt_text(self, token: bytes) -> str:
        return self.decrypt(token).decode("utf-8")
