from collections.abc import Sequence
from datetime import datetime
from uuid import UUID

from app.db.models.application import Application
from app.exceptions.application import ApplicationNotFound
from app.repository.application import ApplicationRepository
from app.security.stateful_token import StatefulTokenCodec


class ApplicationService:
    def __init__(self, repository: ApplicationRepository) -> None:
        self.repository = repository
        self.token_codec = StatefulTokenCodec()

    async def list_applications(self, *, limit: int, offset: int) -> tuple[Sequence[Application], int]:
        return await self.repository.list_registrations(limit=limit, offset=offset)

    async def get_application(self, client_id: UUID) -> Application:
        application = await self.repository.get_registration(client_id)
        if application is None:
            raise ApplicationNotFound()
        return application

    async def create_application(self, *, name: str, enabled: bool) -> tuple[Application, str]:
        client_secret, secret_hash = self._issue_client_secret()
        application = await self.repository.create_registration(name=name, enabled=enabled, secret_hash=secret_hash)
        return application, client_secret

    async def update_application(self, client_id: UUID, *, name: str | None, enabled: bool | None) -> Application:
        application = await self.repository.update_registration(client_id, name=name, enabled=enabled)
        if application is None:
            raise ApplicationNotFound()
        return application

    async def rotate_secret(self, client_id: UUID) -> tuple[str, datetime]:
        client_secret, secret_hash = self._issue_client_secret()
        updated_at = await self.repository.rotate_secret(client_id, secret_hash=secret_hash)
        if updated_at is None:
            raise ApplicationNotFound()
        return client_secret, updated_at

    def _issue_client_secret(self) -> tuple[str, bytes]:
        client_secret = self.token_codec.generate_validator()
        return client_secret, self.token_codec.hash_validator(client_secret)
