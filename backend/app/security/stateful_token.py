import re
import secrets
from hashlib import sha256

from app.exceptions.token import TokenFormatInvalid, TokenSelectorFormatInvalid, TokenValidatorFormatInvalid

_SELECTOR_PATTERN = r"[A-Za-z0-9_-]{22}"
_VALIDATOR_PATTERN = r"[A-Za-z0-9_-]{43}"
_MISSING_VALIDATOR_HASH = bytes(32)
SELECTOR_VALIDATOR_PATTERN = rf"^{_SELECTOR_PATTERN}\.{_VALIDATOR_PATTERN}$"
_selector_pattern = re.compile(_SELECTOR_PATTERN)
_validator_pattern = re.compile(_VALIDATOR_PATTERN)


class StatefulTokenCodec:
    def generate_selector(self) -> str:
        return secrets.token_urlsafe(16)

    def generate_validator(self) -> str:
        return secrets.token_urlsafe(32)

    def encode(self, selector: str, validator: str) -> str:
        return f"{selector}.{validator}"

    def split(self, raw: str) -> tuple[str, str]:
        separator = raw.find(".")
        if separator == -1 or raw.find(".", separator + 1) != -1:
            raise TokenFormatInvalid("Token must contain exactly one '.' separator")

        if not _selector_pattern.fullmatch(raw, 0, separator):
            raise TokenSelectorFormatInvalid()
        if not _validator_pattern.fullmatch(raw, separator + 1):
            raise TokenValidatorFormatInvalid()

        return raw[:separator], raw[separator + 1 :]

    @staticmethod
    def hash_validator(validator: str) -> bytes:
        return sha256(validator.encode("ascii")).digest()

    def verify_validator(self, validator: str, expected_hash: bytes | None) -> bool:
        """Compare digests even when the selector did not match a record."""
        stored_hash = expected_hash if expected_hash is not None else _MISSING_VALIDATOR_HASH
        matches = secrets.compare_digest(self.hash_validator(validator), stored_hash)
        return expected_hash is not None and matches
