from dataclasses import dataclass

from app.containers.mfa import MFAVerificationRequired


@dataclass(frozen=True)
class GeneratedToken:
    value: str
    expires_in: int


@dataclass
class AuthTokens:
    access_token: GeneratedToken
    refresh_token: GeneratedToken


AuthResult = AuthTokens | MFAVerificationRequired
