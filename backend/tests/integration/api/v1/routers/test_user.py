"""HTTP scenarios for app.api.v1.routers.user."""

from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from sqlalchemy import select

from app.constants import Roles
from app.db.models.permission import Permission
from app.repository.role_permission import RolePermissionRepository
from app.service.user_service import UserService

pytestmark = [pytest.mark.postgres, pytest.mark.asyncio(loop_scope="session")]

ADMIN_OPERATIONS = [
    pytest.param("GET", "/api/v1/users", None, id="list"),
    pytest.param("GET", "/api/v1/users/{target}", None, id="get"),
    pytest.param("GET", "/api/v1/users/assignable-roles", None, id="assignable-roles"),
    pytest.param("PATCH", "/api/v1/users/{target}/role", {"role": "admin"}, id="role"),
    pytest.param("PATCH", "/api/v1/users/{target}/active", {"active": False}, id="active"),
    pytest.param("GET", "/api/v1/permissions", None, id="permissions"),
]


@pytest.mark.parametrize("method,path,body", ADMIN_OPERATIONS)
@pytest.mark.parametrize(
    "state,status",
    [
        ("missing", 401),
        ("invalid", 401),
        ("wrong-signature", 401),
        ("expired", 401),
        ("missing-sub", 401),
        ("invalid-sub", 401),
        ("deleted", 401),
        ("user", 403),
        ("disabled", 403),
        ("unverified", 403),
        ("demoted", 403),
    ],
)
async def test_administrative_access_matrix(
    api_client,
    account_factory,
    access_token_factory,
    account_state,
    delete_account,
    mocker,
    method,
    path,
    body,
    state,
    status,
):
    target = await account_factory()
    actor = await account_factory(
        role=Roles.USER if state == "user" else Roles.ADMIN,
        active=state != "disabled",
        email_confirmed=state != "unverified",
    )
    if state == "deleted":
        await delete_account(actor)
    if state != "missing":
        options: dict[str, bool | str | timedelta | None] = {}
        if state == "wrong-signature":
            options["signing_key"] = "different-signing-key-for-admin-tests"
        elif state == "expired":
            options["ttl"] = timedelta(seconds=-10)
        elif state == "missing-sub":
            options["sub"] = None
        elif state == "invalid-sub":
            options["sub"] = "not-a-uuid"
        token = "invalid-token" if state == "invalid" else access_token_factory(actor, **options)
        api_client.cookies.set("access_token", token)
    if state == "demoted":
        await account_state(actor, role="user")

    assign_role = mocker.spy(UserService, "assign_role")
    set_active = mocker.spy(UserService, "set_active")
    response = await api_client.request(method, path.format(target=target.id), json=body)
    assert response.status_code == status, response.text
    assign_role.assert_not_called()
    set_active.assert_not_called()
    # Check observable state as the target, without inspecting its database row.
    api_client.cookies.clear()
    api_client.cookies.set("access_token", access_token_factory(target))
    assert (await api_client.get("/api/v1/users/me")).status_code == 200
    assert (await api_client.get(f"/api/v1/users/{target.id}")).status_code == 403


async def test_admin_can_read_another_user(api_client, account_factory, access_token_factory, account_state):
    admin = await account_factory(role=Roles.ADMIN)
    target = await account_factory(active=False)
    last_login = datetime(2026, 1, 2, 3, 4, tzinfo=UTC)
    await account_state(target, last_login_at=last_login)
    api_client.cookies.set("access_token", access_token_factory(admin))
    response = await api_client.get(f"/api/v1/users/{target.id}")
    assert response.status_code == 200
    user = response.json()
    assert user["id"] == str(target.id)
    assert user["email"] == target.email
    assert user["active"] is False
    assert user["role"] == "user"
    assert datetime.fromisoformat(user["last_login_at"]) == last_login
    assert "hashed_password" not in user
    assert "secret" not in user


async def test_admin_gets_assignable_roles(api_client, account_factory, access_token_factory):
    admin = await account_factory(role=Roles.ADMIN)
    api_client.cookies.set("access_token", access_token_factory(admin))

    response = await api_client.get("/api/v1/users/assignable-roles")

    assert response.status_code == 200
    assert response.json() == ["admin", "admin_viewer", "user"]


async def test_admin_list_paginates_and_counts_users(api_client, account_factory, access_token_factory):
    admin = await account_factory(role=Roles.ADMIN)
    api_client.cookies.set("access_token", access_token_factory(admin))
    before = await api_client.get("/api/v1/users", params={"limit": 1})
    assert before.status_code == 200, before.text
    await account_factory()

    first = await api_client.get("/api/v1/users", params={"limit": 2, "sort_by": "id"})
    assert first.status_code == 200, first.text
    assert first.json()["count"] == before.json()["count"] + 1
    assert len(first.json()["data"]) == 2
    page = await api_client.get("/api/v1/users", params={"limit": 1, "offset": 1, "sort_by": "id"})
    assert page.status_code == 200
    assert page.json()["count"] == first.json()["count"]
    [user] = page.json()["data"]
    assert [user] == first.json()["data"][1:2]
    detail = await api_client.get(f"/api/v1/users/{user['id']}")
    assert detail.status_code == 200
    assert {"active", "role", "last_login_at"} <= user.keys()
    assert user == detail.json()


@pytest.mark.parametrize("operation", ["role", "active"])
async def test_admin_changes_target_and_gets_updated_user(api_client, account_factory, access_token_factory, operation):
    admin = await account_factory(role=Roles.ADMIN)
    target = await account_factory()
    api_client.cookies.set("access_token", access_token_factory(admin))
    body = {"role": "admin"} if operation == "role" else {"active": False}
    response = await api_client.patch(f"/api/v1/users/{target.id}/{operation}", json=body)
    assert response.status_code == 200, response.text
    assert response.json()["id"] == str(target.id)
    api_client.cookies.clear()
    api_client.cookies.set("access_token", access_token_factory(target))
    if operation == "role":
        assert (await api_client.get(f"/api/v1/users/{target.id}")).status_code == 200
    else:
        assert (await api_client.get("/api/v1/users/me")).status_code == 403


@pytest.mark.parametrize(
    "method,suffix,body",
    [
        ("GET", "", None),
        ("PATCH", "/role", {"role": "admin"}),
        ("PATCH", "/active", {"active": False}),
    ],
)
async def test_admin_gets_not_found_for_unknown_user(
    api_client, account_factory, access_token_factory, method, suffix, body
):
    admin = await account_factory(role=Roles.ADMIN)
    api_client.cookies.set("access_token", access_token_factory(admin))
    response = await api_client.request(method, f"/api/v1/users/{uuid4()}{suffix}", json=body)
    assert response.status_code == 404
    assert response.json()["error"] == "user_not_found"


async def test_admin_role_removal_applies_to_existing_jwt(
    api_client, account_factory, access_token_factory, account_state
):
    admin = await account_factory(role=Roles.ADMIN)
    target = await account_factory()
    api_client.cookies.set("access_token", access_token_factory(admin))
    assert (await api_client.get(f"/api/v1/users/{target.id}")).status_code == 200
    await account_state(admin, role="user")
    assert (await api_client.get(f"/api/v1/users/{target.id}")).status_code == 403


async def test_current_permissions_override_false_legacy_admin_claim(api_client, account_factory, access_token_factory):
    admin = await account_factory(role=Roles.ADMIN)
    api_client.cookies.set("access_token", access_token_factory(admin, is_admin=False))
    assert (await api_client.get(f"/api/v1/users/{admin.id}")).status_code == 200


async def test_user_cannot_promote_self(api_client, account_factory, access_token_factory):
    account = await account_factory()
    api_client.cookies.set("access_token", access_token_factory(account))
    response = await api_client.patch(f"/api/v1/users/{account.id}/role", json={"role": "admin"})
    assert response.status_code == 403
    assert (await api_client.get(f"/api/v1/users/{account.id}")).status_code == 403
    assert (await api_client.get("/api/v1/users/me")).status_code == 200


@pytest.mark.parametrize("query", [{"limit": 0}, {"offset": -1}, {"sort_order": "invalid"}])
async def test_admin_list_rejects_invalid_pagination(api_client, account_factory, access_token_factory, query):
    admin = await account_factory(role=Roles.ADMIN)
    api_client.cookies.set("access_token", access_token_factory(admin))
    assert (await api_client.get("/api/v1/users", params=query)).status_code == 422


async def test_user_read_grant_is_read_only_and_revocable(
    api_client, account_factory, access_token_factory, session_factory
):
    actor = await account_factory()
    target = await account_factory()
    token = access_token_factory(actor)
    api_client.cookies.set("access_token", token)
    routes = ("/api/v1/users", f"/api/v1/users/{target.id}")

    async with session_factory.begin() as session:
        permission_id = await session.scalar(
            select(Permission.id).where(Permission.resource == "user", Permission.action == "read")
        )
        assert permission_id is not None
        await RolePermissionRepository(session).grant(actor.role_id, permission_id)

    for route in routes:
        assert (await api_client.get(route)).status_code == 200
    assert (await api_client.patch(f"{routes[1]}/role", json={"role": "admin"})).status_code == 403
    assert (await api_client.patch(f"{routes[1]}/active", json={"active": False})).status_code == 403

    async with session_factory.begin() as session:
        await RolePermissionRepository(session).revoke(actor.role_id, permission_id)

    assert api_client.cookies.get("access_token") == token
    for route in routes:
        assert (await api_client.get(route)).status_code == 403
