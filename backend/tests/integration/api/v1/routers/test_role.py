from uuid import uuid4

import pytest

from app.constants import Roles

pytestmark = [pytest.mark.postgres, pytest.mark.asyncio(loop_scope="session")]

ROLES_URL = "/api/v1/roles"
PERMISSIONS_URL = "/api/v1/permissions"
USERS_URL = "/api/v1/users"
APPLICATIONS_URL = "/api/v1/applications"
PROVIDERS_URL = "/api/v1/identity-providers"


async def test_admin_manages_role_and_its_permissions(api_client, account_factory, access_token_factory):
    admin = await account_factory(role=Roles.ADMIN)
    api_client.cookies.set("access_token", access_token_factory(admin))
    resource = f"backtest-{uuid4().hex[:12]}"
    read, run = f"{resource}:read", f"{resource}:run"
    name = f"Backtest Operator {uuid4().hex[:8]}"

    for action, description in (("read", ""), ("run", None)):
        response = await api_client.post(
            PERMISSIONS_URL, json={"resource": resource, "action": action, "description": description}
        )
        assert response.status_code == 201, response.text
        assert response.json()["description"] == description

    duplicate = await api_client.post(PERMISSIONS_URL, json={"resource": resource, "action": "run"})
    assert duplicate.status_code == 409
    assert duplicate.json()["error"] == "permission_already_exists"
    resources = await api_client.get(f"{PERMISSIONS_URL}/resources")
    assert resources.status_code == 200
    assert resource in resources.json()
    matching = await api_client.get(PERMISSIONS_URL, params={"resource": resource, "search": ":run"})
    assert matching.status_code == 200
    assert [permission["code"] for permission in matching.json()["data"]] == [run]

    response = await api_client.post(
        ROLES_URL, json={"name": name, "description": "Operate backtests", "permissions": [run, read]}
    )
    assert response.status_code == 201, response.text
    role = response.json()
    role_url = f"{ROLES_URL}/{role['id']}"
    assert role["permissions"] == [read, run]
    assert (await api_client.get(role_url)).json() == role

    roles = await api_client.get(ROLES_URL, params={"search": name, "limit": 1})
    assert roles.json() == {"data": [role], "count": 1}

    duplicate_role = await api_client.post(ROLES_URL, json={"name": name})
    assert duplicate_role.status_code == 409
    assert duplicate_role.json()["message"] == "Role already exists"

    other = await api_client.post(ROLES_URL, json={"name": f"{name} alternate", "description": ""})
    assert other.status_code == 201
    assert other.json()["description"] == ""
    conflict = await api_client.put(role_url, json={"name": other.json()["name"], "permissions": []})
    assert conflict.status_code == 409
    assert conflict.json()["message"] == "Role already exists"
    assert (await api_client.get(role_url)).json() == role

    invalid = await api_client.put(role_url, json={"name": name, "permissions": [read, f"{resource}:missing"]})
    assert invalid.status_code == 422, invalid.text
    assert (await api_client.get(role_url)).json() == role

    updated = await api_client.put(role_url, json={"name": f"{name} updated", "description": "", "permissions": [run]})
    assert updated.status_code == 200, updated.text
    assert (await api_client.get(role_url)).json() == updated.json()
    assert updated.json()["permissions"] == [run]
    assert updated.json()["description"] == ""

    cleared = await api_client.put(role_url, json={"name": f"{name} updated", "description": "", "permissions": []})
    assert cleared.status_code == 200, cleared.text
    assert cleared.json()["permissions"] == []
    assert (await api_client.get(role_url)).json() == cleared.json()


async def test_access_management_requires_admin_and_protects_built_in_roles(
    api_client, account_factory, access_token_factory
):
    user = await account_factory(role=Roles.USER)
    api_client.cookies.set("access_token", access_token_factory(user, is_admin=True))
    assert (await api_client.get(ROLES_URL)).status_code == 403
    assert (await api_client.post(PERMISSIONS_URL, json={"resource": "backtest", "action": "read"})).status_code == 403

    admin = await account_factory(role=Roles.ADMIN)
    api_client.cookies.set("access_token", access_token_factory(admin))
    response = await api_client.get(ROLES_URL, params={"search": "admin"})
    assert response.status_code == 200, response.text
    built_in = next(role for role in response.json()["data"] if role["name"] == "admin")
    rejected = await api_client.put(f"{ROLES_URL}/{built_in['id']}", json={"name": "renamed", "permissions": []})
    assert rejected.status_code == 403
    assert rejected.json()["error"] == "system_role_read_only"
    assert (await api_client.get(f"{ROLES_URL}/{built_in['id']}")).json() == built_in


async def test_admin_can_assign_the_builtin_read_only_admin_role(api_client, account_factory, access_token_factory):
    admin = await account_factory(role=Roles.ADMIN)
    viewer = await account_factory()
    user_url = f"{USERS_URL}/{viewer.id}"
    viewer_token = access_token_factory(viewer)

    api_client.cookies.set("access_token", access_token_factory(admin))
    created = await api_client.post(APPLICATIONS_URL, json={"client_name": "Crypto Backtest"})
    assert created.status_code == 201
    application_url = f"{APPLICATIONS_URL}/{created.json()['client_id']}"
    provider_id = f"provider-{uuid4().hex}"
    provider_url = f"{PROVIDERS_URL}/{provider_id}"
    provider_payload = {
        "id": provider_id,
        "name": "Test provider",
        "protocol": "saml",
        "config": {
            "entity_id": "https://id.example.com/saml",
            "sso_url": "https://id.example.com/sso",
            "signing_certificate": "public-certificate",
        },
    }
    assert (await api_client.post(PROVIDERS_URL, json=provider_payload)).status_code == 201
    viewer_roles = await api_client.get(ROLES_URL, params={"search": Roles.ADMIN_VIEWER})
    assert viewer_roles.status_code == 200
    [viewer_role] = viewer_roles.json()["data"]
    role_url = f"{ROLES_URL}/{viewer_role['id']}"
    response = await api_client.patch(f"{user_url}/role", json={"role": Roles.ADMIN_VIEWER})
    assert response.status_code == 200

    api_client.cookies.set("access_token", viewer_token)
    read_routes = (
        USERS_URL,
        user_url,
        APPLICATIONS_URL,
        application_url,
        ROLES_URL,
        role_url,
        PERMISSIONS_URL,
        f"{PERMISSIONS_URL}/resources",
        PROVIDERS_URL,
        provider_url,
    )
    for url in read_routes:
        assert (await api_client.get(url)).status_code == 200, url
    for method, url, body in (
        ("GET", f"{USERS_URL}/assignable-roles", None),
        ("PATCH", f"{user_url}/role", {"role": Roles.ADMIN}),
        ("PATCH", f"{user_url}/active", {"active": False}),
        ("POST", APPLICATIONS_URL, {"client_name": "Another app"}),
        ("PATCH", application_url, {"enabled": True}),
        ("POST", f"{application_url}/rotate-secret", None),
        ("POST", ROLES_URL, {"name": "Another role"}),
        ("PUT", role_url, {"name": "Changed role", "permissions": []}),
        ("POST", PERMISSIONS_URL, {"resource": "example", "action": "read"}),
        ("POST", PROVIDERS_URL, provider_payload),
        ("PATCH", provider_url, {"enabled": True}),
        ("PATCH", f"{provider_url}/config", {"sso_url": "https://id.example.com/sign-in"}),
        ("PUT", f"{provider_url}/config", provider_payload["config"]),
        ("DELETE", provider_url, None),
    ):
        assert (await api_client.request(method, url, json=body)).status_code == 403

    api_client.cookies.set("access_token", access_token_factory(admin))
    assert (await api_client.patch(f"{user_url}/role", json={"role": Roles.USER})).status_code == 200
    api_client.cookies.set("access_token", viewer_token)
    for url in read_routes:
        assert (await api_client.get(url)).status_code == 403, url
