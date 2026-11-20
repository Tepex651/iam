import secrets
from hashlib import sha256

from app.exceptions.token import TokenFormatInvalid

_MISSING_VALIDATOR_HASH = bytes(32)


class StatefulTokenCodec:
    def generate_selector(self) -> str:
        return secrets.token_urlsafe(16)

    def generate_validator(self) -> str:
        return secrets.token_urlsafe(32)

    def encode(self, selector: str, validator: str) -> str:
        return f"{selector}.{validator}"

    def split(self, raw: str) -> tuple[str, str]:
        if raw.count(".") != 1:
            raise TokenFormatInvalid("Token must contain exactly one '.' separator")

        selector, validator = raw.split(".", 1)

        return selector, validator

    @staticmethod
    def hash_validator(validator: str) -> bytes:
        return sha256(validator.encode("utf-8")).digest()

    def verify_validator(self, validator: str, expected_hash: bytes | None) -> bool:
        """Compare digests even when the selector did not match a record."""
        stored_hash = expected_hash if expected_hash is not None else _MISSING_VALIDATOR_HASH
        matches = secrets.compare_digest(self.hash_validator(validator), stored_hash)
        return expected_hash is not None and matches
