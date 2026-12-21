from uuid import uuid4

import pytest

pytestmark = [pytest.mark.postgres, pytest.mark.asyncio(loop_scope="session")]

ROLES = "/api/v1/roles"
PERMISSIONS = "/api/v1/permissions"


async def test_admin_manages_role_and_its_permissions(api_client, account_factory, access_token_factory):
    admin = await account_factory(role="admin")
    api_client.cookies.set("access_token", access_token_factory(admin, is_admin=True))
    resource = f"backtest-{uuid4().hex[:12]}"
    read, run = f"{resource}:read", f"{resource}:run"
    name = f"Backtest Operator {uuid4().hex[:8]}"

    for action, description in (("read", ""), ("run", None)):
        response = await api_client.post(
            PERMISSIONS, json={"resource": resource, "action": action, "description": description}
        )
        assert response.status_code == 201, response.text
        assert response.json()["description"] == description

    duplicate = await api_client.post(PERMISSIONS, json={"resource": resource, "action": "run"})
    assert duplicate.status_code == 409
    assert duplicate.json()["error"] == "permission_already_exists"
    resources = await api_client.get(f"{PERMISSIONS}/resources")
    assert resources.status_code == 200
    assert resource in resources.json()
    matching = await api_client.get(PERMISSIONS, params={"resource": resource, "search": ":run"})
    assert matching.status_code == 200
    assert [permission["code"] for permission in matching.json()["data"]] == [run]

    response = await api_client.post(
        ROLES, json={"name": name, "description": "Operate backtests", "permissions": [run, read]}
    )
    assert response.status_code == 201, response.text
    role = response.json()
    role_url = f"{ROLES}/{role['id']}"
    assert role["editable"] is True
    assert role["permissions"] == [read, run]
    assert (await api_client.get(role_url)).json() == role

    roles = await api_client.get(ROLES, params={"search": name, "limit": 1})
    assert roles.json() == {"data": [role], "count": 1}

    duplicate_role = await api_client.post(ROLES, json={"name": name})
    assert duplicate_role.status_code == 409
    assert duplicate_role.json()["message"] == "Role already exists"

    other = await api_client.post(ROLES, json={"name": f"{name} alternate", "description": ""})
    assert other.status_code == 201
    assert other.json()["description"] == ""
    conflict = await api_client.put(role_url, json={"name": other.json()["name"], "permissions": []})
    assert conflict.status_code == 409
    assert conflict.json()["message"] == "Role already exists"
    assert (await api_client.get(role_url)).json() == role

    invalid = await api_client.put(role_url, json={"name": name, "permissions": [read, f"{resource}:missing"]})
    assert invalid.status_code == 422, invalid.text
    assert (await api_client.get(role_url)).json() == role

    updated = await api_client.put(role_url, json={"name": f"{name} updated", "description": "", "permissions": []})
    assert updated.status_code == 200, updated.text
    assert (await api_client.get(role_url)).json() == updated.json()
    assert updated.json()["permissions"] == []
    assert updated.json()["description"] == ""


async def test_access_management_requires_admin_and_protects_built_in_roles(
    api_client, account_factory, access_token_factory
):
    user = await account_factory(role="user")
    api_client.cookies.set("access_token", access_token_factory(user, is_admin=True))
    assert (await api_client.get(ROLES)).status_code == 403
    assert (await api_client.post(PERMISSIONS, json={"resource": "backtest", "action": "read"})).status_code == 403

    admin = await account_factory(role="admin")
    api_client.cookies.set("access_token", access_token_factory(admin, is_admin=False))
    response = await api_client.get(ROLES, params={"search": "admin"})
    assert response.status_code == 200, response.text
    built_in = next(role for role in response.json()["data"] if role["name"] == "admin")
    assert built_in["editable"] is False
    rejected = await api_client.put(f"{ROLES}/{built_in['id']}", json={"name": "renamed", "permissions": []})
    assert rejected.status_code == 403
    assert rejected.json()["error"] == "system_role_read_only"
    assert (await api_client.get(f"{ROLES}/{built_in['id']}")).json() == built_in
