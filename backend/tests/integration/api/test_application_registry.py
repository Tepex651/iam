from uuid import uuid4

import pytest
from fastapi import Depends, Response
from sqlalchemy import delete, insert, select, update
from sqlalchemy.exc import IntegrityError

from app.api.dependencies.auth import require_permission
from app.constants import RoleScope
from app.constants import Roles
from app.db.models.application import Application
from app.db.models.permission import Permission
from app.db.models.role import Role
from app.db.models.user import User
from app.repository.role_permission import RolePermissionRepository

pytestmark = [pytest.mark.postgres, pytest.mark.asyncio(loop_scope="session")]

READ_PROBE = "/test/permissions/application/read"
WRITE_PROBE = "/test/permissions/application/write"


@pytest.fixture
def permission_probe_routes(api_app, monkeypatch):
    async def probe() -> Response:
        return Response(status_code=204)

    monkeypatch.setattr(api_app.router, "routes", api_app.router.routes.copy())
    api_app.add_api_route(READ_PROBE, probe, dependencies=[Depends(require_permission("application:read"))])
    api_app.add_api_route(WRITE_PROBE, probe, dependencies=[Depends(require_permission("application:write"))])


async def test_registry_schema_defaults(session_factory):
    validator_hash = bytes(range(32))
    async with session_factory.begin() as session:
        result = await session.execute(
            insert(Application)
            .values(name="Test application", secret_hash=validator_hash)
            .returning(Application.enabled, Application.secret_hash, Application.created_at, Application.updated_at)
        )
        enabled, stored_hash, created_at, updated_at = result.one()

    assert enabled is False
    assert stored_hash == validator_hash
    assert created_at.tzinfo is not None
    assert updated_at == created_at


@pytest.mark.parametrize("length", [31, 33])
async def test_registry_rejects_incorrect_hash_length(session_factory, length):
    with pytest.raises(IntegrityError, match="ck_applications_secret_hash_length"):
        async with session_factory.begin() as session:
            await session.execute(insert(Application).values(name="Test application", secret_hash=bytes(length)))


async def test_registry_permissions_are_seeded_for_admin_and_viewer(session_factory):
    async with session_factory() as session:
        permissions = await session.scalars(select(Permission).where(Permission.resource == "application"))
        grants = await session.execute(
            select(Role.name, Permission.action).join(Role.permissions).where(Permission.resource == "application")
        )

    assert sorted(permission.code for permission in permissions) == ["application:read", "application:write"]
    assert sorted(grants.all()) == [("admin", "read"), ("admin", "write"), ("admin_viewer", "read")]


@pytest.mark.usefixtures("permission_probe_routes")
@pytest.mark.parametrize(
    "state, expected",
    [("anonymous", 401), ("invalid", 401), ("user", 403), ("disabled", 403), ("unconfirmed", 403), ("admin", 204)],
)
async def test_require_permission_uses_current_user(api_client, account_factory, access_token_factory, state, expected):
    if state == "invalid":
        api_client.cookies.set("access_token", "invalid")
    elif state != "anonymous":
        account = await account_factory(
            role=Roles.USER if state == "user" else Roles.ADMIN,
            active=state != "disabled",
            email_confirmed=state != "unconfirmed",
        )
        api_client.cookies.set("access_token", access_token_factory(account))

    assert (await api_client.get(READ_PROBE)).status_code == expected
    assert (await api_client.get(WRITE_PROBE)).status_code == expected


@pytest.mark.usefixtures("permission_probe_routes")
async def test_removed_admin_role_is_denied_on_next_request_with_same_token(
    api_client, account_factory, access_token_factory, account_state
):
    account = await account_factory(role=Roles.ADMIN)
    token = access_token_factory(account)
    api_client.cookies.set("access_token", token)
    assert (await api_client.get(WRITE_PROBE)).status_code == 204

    await account_state(account, role="user")

    assert api_client.cookies.get("access_token") == token
    assert (await api_client.get(WRITE_PROBE)).status_code == 403


@pytest.mark.usefixtures("permission_probe_routes", "concurrent_session_factory")
async def test_revoked_permission_is_denied_on_next_request_with_same_token(
    api_client, account_factory, access_token_factory, session_factory
):
    account = await account_factory()
    async with session_factory.begin() as session:
        role = Role(name=f"test-application-reader-{uuid4().hex[:12]}", scope=RoleScope.PLATFORM)
        session.add(role)
        await session.flush()
        role_id = role.id
        read_permission_id = (
            await session.scalars(
                select(Permission.id).where(Permission.resource == "application", Permission.action == "read")
            )
        ).one()
        await RolePermissionRepository(session).grant(role_id, read_permission_id)
        await session.execute(update(User).where(User.id == account.id).values(role_id=role_id))

    token = access_token_factory(account)
    api_client.cookies.set("access_token", token)
    try:
        assert (await api_client.get(READ_PROBE)).status_code == 204
        assert (await api_client.get(WRITE_PROBE)).status_code == 403

        async with session_factory.begin() as session:
            await RolePermissionRepository(session).revoke(role_id, read_permission_id)

        assert api_client.cookies.get("access_token") == token
        assert (await api_client.get(READ_PROBE)).status_code == 403
    finally:
        async with session_factory.begin() as session:
            await session.execute(update(User).where(User.id == account.id).values(role_id=account.role_id))
            await RolePermissionRepository(session).revoke_all_from_role(role_id)
            await session.execute(delete(Role).where(Role.id == role_id))
