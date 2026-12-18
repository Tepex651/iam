from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from sqlalchemy import select

from app.db.models.application import Application
from app.db.models.permission import Permission
from app.repository.role_permission import RolePermissionRepository

pytestmark = [pytest.mark.postgres, pytest.mark.asyncio(loop_scope="session")]

APPLICATIONS = "/api/v1/applications"


@pytest.fixture
def application_factory(session_factory):
    async def create(name, *, created_at=None, enabled=False):
        application = Application(name=name, secret_hash=bytes(32), enabled=enabled)
        if created_at is not None:
            application.created_at = created_at
            application.updated_at = created_at + timedelta(minutes=1)
        async with session_factory.begin() as session:
            session.add(application)
        return application

    return create


@pytest.fixture
def admin_session(api_client, account_factory, access_token_factory):
    async def sign_in():
        account = await account_factory(role="admin")
        api_client.cookies.set("access_token", access_token_factory(account))

    return sign_in


async def test_list_applications_uses_stable_order_and_total(api_client, admin_session, application_factory):
    await admin_session()
    created_at = datetime(2026, 12, 18, tzinfo=UTC)
    oldest = await application_factory("Oldest", created_at=created_at - timedelta(days=1))
    tied = [await application_factory(name, created_at=created_at, enabled=True) for name in ("First", "Second")]
    expected = sorted(tied, key=lambda app: app.id, reverse=True) + [oldest]

    for offset, application in enumerate(expected):
        response = await api_client.get(APPLICATIONS, params={"limit": 1, "offset": offset})
        assert response.status_code == 200, response.text
        assert response.json() == {
            "data": [
                {
                    "client_id": str(application.id),
                    "client_name": application.name,
                    "enabled": application.enabled,
                    "created_at": application.created_at.isoformat().replace("+00:00", "Z"),
                }
            ],
            "count": 3,
        }

    empty_page = await api_client.get(APPLICATIONS, params={"offset": 3})
    assert empty_page.json() == {"data": [], "count": 3}


async def test_application_detail_includes_updated_at_and_omits_credentials(
    api_client, admin_session, application_factory
):
    await admin_session()
    application = await application_factory("Crypto Backtest", created_at=datetime(2026, 12, 18, tzinfo=UTC))
    response = await api_client.get(f"{APPLICATIONS}/{application.id}")
    assert response.status_code == 200, response.text
    assert response.json() == {
        "client_id": str(application.id),
        "client_name": "Crypto Backtest",
        "enabled": False,
        "created_at": "2026-12-18T00:00:00Z",
        "updated_at": "2026-12-18T00:01:00Z",
    }


@pytest.mark.parametrize("suffix, status_code", [(str(uuid4()), 404), ("invalid", 422)])
async def test_application_detail_rejects_missing_or_invalid_ids(api_client, admin_session, suffix, status_code):
    await admin_session()
    assert (await api_client.get(f"{APPLICATIONS}/{suffix}")).status_code == status_code


@pytest.mark.parametrize("params", [{"limit": 0}, {"limit": 1001}, {"offset": -1}, {"offset": "invalid"}])
async def test_list_applications_validates_pagination(api_client, admin_session, params):
    await admin_session()
    assert (await api_client.get(APPLICATIONS, params=params)).status_code == 422


async def test_application_endpoints_use_current_read_permission(
    api_client, application_factory, account_factory, access_token_factory, session_factory
):
    application = await application_factory("Crypto Backtest")
    routes = (APPLICATIONS, f"{APPLICATIONS}/{application.id}")
    for route in routes:
        assert (await api_client.get(route)).status_code == 401

    account = await account_factory()
    token = access_token_factory(account, is_admin=True)
    api_client.cookies.set("access_token", token)
    for route in routes:
        assert (await api_client.get(route)).status_code == 403

    async with session_factory.begin() as session:
        read_id = (
            await session.scalars(
                select(Permission.id).where(Permission.resource == "application", Permission.action == "read")
            )
        ).one()
        await RolePermissionRepository(session).grant(account.role_id, read_id)

    for route in routes:
        assert (await api_client.get(route)).status_code == 200

    async with session_factory.begin() as session:
        await RolePermissionRepository(session).revoke(account.role_id, read_id)

    assert api_client.cookies.get("access_token") == token
    for route in routes:
        assert (await api_client.get(route)).status_code == 403
