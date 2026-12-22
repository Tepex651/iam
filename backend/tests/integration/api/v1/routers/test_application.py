from base64 import urlsafe_b64decode
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from uuid import UUID, uuid4

import pytest
from sqlalchemy import select

from app.constants import Roles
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
        account = await account_factory(role=Roles.ADMIN)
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
    response = await api_client.get(f"{APPLICATIONS}/{suffix}")
    assert response.status_code == status_code
    assert response.json()["error"] == ("application_not_found" if status_code == 404 else "validation_error")


@pytest.mark.parametrize("params", [{"limit": 0}, {"limit": 1001}, {"offset": -1}, {"offset": "invalid"}])
async def test_list_applications_validates_pagination(api_client, admin_session, params):
    await admin_session()
    assert (await api_client.get(APPLICATIONS, params=params)).status_code == 422


@pytest.mark.parametrize("role", [Roles.USER, Roles.ADMIN])
async def test_application_endpoints_use_current_read_permission(
    api_client, application_factory, account_factory, access_token_factory, session_factory, role
):
    application = await application_factory("Crypto Backtest")
    routes = (APPLICATIONS, f"{APPLICATIONS}/{application.id}")
    for route in routes:
        assert (await api_client.get(route)).status_code == 401

    account = await account_factory(role=role)
    token = access_token_factory(account)
    api_client.cookies.set("access_token", token)
    for route in routes:
        expected = 200 if role == Roles.ADMIN else 403
        assert (await api_client.get(route)).status_code == expected

    async with session_factory.begin() as session:
        read_id = (
            await session.scalars(
                select(Permission.id).where(Permission.resource == "application", Permission.action == "read")
            )
        ).one()
        if role == Roles.USER:
            await RolePermissionRepository(session).grant(account.role_id, read_id)

    for route in routes:
        assert (await api_client.get(route)).status_code == 200

    async with session_factory.begin() as session:
        await RolePermissionRepository(session).revoke(account.role_id, read_id)

    assert api_client.cookies.get("access_token") == token
    for route in routes:
        assert (await api_client.get(route)).status_code == 403


@pytest.mark.parametrize("enabled_input, expected_enabled", [({}, False), ({"enabled": True}, True)])
async def test_create_application_issues_secret_once(
    api_client, admin_session, session_factory, enabled_input, expected_enabled
):
    await admin_session()
    response = await api_client.post(APPLICATIONS, json={"client_name": "  Crypto Backtest  ", **enabled_input})
    assert response.status_code == 201, response.text
    assert response.headers["cache-control"] == "no-store"
    assert response.headers["content-type"] == "application/json"
    created = response.json()
    assert set(created) == {
        "client_id",
        "client_name",
        "enabled",
        "created_at",
        "client_secret",
        "client_secret_expires_at",
    }
    assert created["client_name"] == "Crypto Backtest"
    assert created["enabled"] is expected_enabled
    assert created["client_secret_expires_at"] == 0
    secret = created["client_secret"]
    assert len(secret) == 43
    assert len(urlsafe_b64decode(secret + "=")) == 32
    async with session_factory() as session:
        application = await session.get(Application, UUID(created["client_id"]))
        assert application is not None
        assert application.secret_hash == sha256(secret.encode("ascii")).digest()
        assert application.created_at == application.updated_at

    detail = await api_client.get(f"{APPLICATIONS}/{created['client_id']}")
    assert detail.status_code == 200
    assert detail.json() == {key: created[key] for key in ("client_id", "client_name", "enabled", "created_at")} | {
        "updated_at": created["created_at"],
    }


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"client_name": "   "},
        {"client_name": "a" * 101},
        {"client_name": None},
        {"client_name": "Backtest", "enabled": "true"},
        {"client_name": "Backtest", "enabled": None},
        {"client_name": "Backtest", "client_secret": "caller-supplied"},
    ],
)
async def test_post_rejects_invalid_registration(api_client, admin_session, payload):
    await admin_session()
    assert (await api_client.post(APPLICATIONS, json=payload)).status_code == 422


async def test_patch_changes_only_supplied_metadata(api_client, admin_session, application_factory, session_factory):
    await admin_session()
    application = await application_factory("Backtest", created_at=datetime(2026, 1, 1, tzinfo=UTC), enabled=True)
    path = f"{APPLICATIONS}/{application.id}"
    before = (await api_client.get(path)).json()

    renamed = await api_client.patch(path, json={"client_name": "  Renamed  "})
    assert renamed.status_code == 200, renamed.text
    assert renamed.json() == before | {"client_name": "Renamed", "updated_at": renamed.json()["updated_at"]}
    assert datetime.fromisoformat(renamed.json()["updated_at"]) > datetime.fromisoformat(before["updated_at"])

    disabled = await api_client.patch(path, json={"enabled": False})
    assert disabled.status_code == 200, disabled.text
    assert disabled.json() == renamed.json() | {"enabled": False, "updated_at": disabled.json()["updated_at"]}

    same = await api_client.patch(path, json={"enabled": False})
    assert same.status_code == 200, same.text
    assert same.json() == disabled.json()

    async with session_factory() as session:
        stored = await session.get(Application, application.id)
        assert stored is not None
        assert stored.secret_hash == application.secret_hash


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"client_name": None},
        {"client_name": " "},
        {"client_name": "a" * 101},
        {"enabled": None},
        {"enabled": "false"},
        {"client_id": str(uuid4())},
        {"client_secret": "caller-supplied"},
    ],
)
async def test_patch_rejects_invalid_fields(api_client, admin_session, application_factory, payload):
    await admin_session()
    application = await application_factory("Backtest")
    assert (await api_client.patch(f"{APPLICATIONS}/{application.id}", json=payload)).status_code == 422


@pytest.mark.parametrize("suffix, status_code", [(str(uuid4()), 404), ("invalid", 422)])
async def test_patch_rejects_missing_or_invalid_ids(api_client, admin_session, suffix, status_code):
    await admin_session()
    response = await api_client.patch(f"{APPLICATIONS}/{suffix}", json={"enabled": True})
    assert response.status_code == status_code
    assert response.json()["error"] == ("application_not_found" if status_code == 404 else "validation_error")


async def test_application_writes_require_write_permission(
    api_client, application_factory, account_factory, access_token_factory, session_factory
):
    application = await application_factory("Backtest")
    path = f"{APPLICATIONS}/{application.id}"
    assert (await api_client.post(APPLICATIONS, json={"client_name": "New"})).status_code == 401
    assert (await api_client.patch(path, json={"enabled": True})).status_code == 401

    account = await account_factory()
    token = access_token_factory(account)
    api_client.cookies.set("access_token", token)
    async with session_factory.begin() as session:
        permissions = await session.execute(
            select(Permission.action, Permission.id).where(Permission.resource == "application")
        )
        ids = dict(permissions.tuples().all())
        await RolePermissionRepository(session).grant(account.role_id, ids["read"])

    assert (await api_client.get(path)).status_code == 200
    assert (await api_client.post(APPLICATIONS, json={"client_name": "New"})).status_code == 403
    assert (await api_client.patch(path, json={"enabled": True})).status_code == 403
    async with session_factory.begin() as session:
        repo = RolePermissionRepository(session)
        await repo.revoke(account.role_id, ids["read"])
        await repo.grant(account.role_id, ids["write"])

    assert (await api_client.get(path)).status_code == 403
    assert (await api_client.post(APPLICATIONS, json={"client_name": "New"})).status_code == 201
    assert (await api_client.patch(path, json={"enabled": True})).status_code == 200


@pytest.mark.parametrize("enabled", [False, True])
async def test_rotate_application_secret_replaces_hash_and_returns_secret_once(
    api_client, admin_session, application_factory, session_factory, enabled
):
    await admin_session()
    application = await application_factory("Backtest", enabled=enabled, created_at=datetime(2026, 1, 1, tzinfo=UTC))
    path = f"{APPLICATIONS}/{application.id}"
    before = (await api_client.get(path)).json()
    previous_hash = application.secret_hash

    for _ in range(2):
        rotation = await api_client.post(f"{path}/rotate-secret")
        assert rotation.status_code == 200, rotation.text
        assert rotation.headers["cache-control"] == "no-store"
        issued = rotation.json()
        assert set(issued) == {"client_id", "client_secret", "client_secret_expires_at", "updated_at"}
        assert issued["client_id"] == str(application.id)
        assert issued["client_secret_expires_at"] == 0
        secret = issued["client_secret"]
        assert len(secret) == 43
        assert len(urlsafe_b64decode(secret + "=")) == 32

        async with session_factory() as session:
            stored = await session.get(Application, application.id)
            assert stored is not None
            assert stored.secret_hash == sha256(secret.encode("ascii")).digest()
            assert stored.secret_hash != previous_hash
            previous_hash = stored.secret_hash

        detail = await api_client.get(path)
        assert detail.json() == before | {"updated_at": issued["updated_at"]}
        assert datetime.fromisoformat(issued["updated_at"]) > datetime.fromisoformat(before["updated_at"])

    listed = await api_client.get(APPLICATIONS)
    item = next(item for item in listed.json()["data"] if item["client_id"] == str(application.id))
    assert item == {key: before[key] for key in ("client_id", "client_name", "enabled", "created_at")}


async def test_rotate_application_secret_rejects_a_body_without_changing_hash(
    api_client, admin_session, application_factory, session_factory
):
    await admin_session()
    application = await application_factory("Backtest")
    response = await api_client.post(f"{APPLICATIONS}/{application.id}/rotate-secret", json={})
    assert response.status_code == 422
    async with session_factory() as session:
        stored = await session.get(Application, application.id)
        assert stored is not None
        assert stored.secret_hash == application.secret_hash


@pytest.mark.parametrize("client_id, expected", [(str(uuid4()), 404), ("invalid", 422)])
async def test_rotate_application_secret_rejects_missing_or_invalid_ids(api_client, admin_session, client_id, expected):
    await admin_session()
    response = await api_client.post(f"{APPLICATIONS}/{client_id}/rotate-secret")
    assert response.status_code == expected
    assert response.json()["error"] == ("application_not_found" if expected == 404 else "validation_error")


async def test_rotate_application_secret_requires_write_permission(
    api_client, application_factory, account_factory, access_token_factory, session_factory
):
    application = await application_factory("Backtest")
    path = f"{APPLICATIONS}/{application.id}/rotate-secret"
    assert (await api_client.post(path)).status_code == 401

    account = await account_factory()
    token = access_token_factory(account)
    api_client.cookies.set("access_token", token)
    async with session_factory.begin() as session:
        permissions = await session.execute(
            select(Permission.action, Permission.id).where(Permission.resource == "application")
        )
        ids = dict(permissions.tuples().all())
        await RolePermissionRepository(session).grant(account.role_id, ids["read"])

    assert (await api_client.post(path)).status_code == 403
    async with session_factory.begin() as session:
        repo = RolePermissionRepository(session)
        await repo.revoke(account.role_id, ids["read"])
        await repo.grant(account.role_id, ids["write"])

    assert (await api_client.post(path)).status_code == 200
    async with session_factory.begin() as session:
        await RolePermissionRepository(session).revoke(account.role_id, ids["write"])

    assert api_client.cookies.get("access_token") == token
    assert (await api_client.post(path)).status_code == 403
