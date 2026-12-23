from datetime import UTC, datetime
from uuid import uuid4

import pytest
import pytest_asyncio
from sqlalchemy import delete, select, update
from sqlalchemy.exc import IntegrityError, OperationalError

from app.constants import PROJECT_READ, PROJECT_VIEWER, Roles, RoleScope
from app.db.models.organization import Organization
from app.db.models.project import Project
from app.db.models.role import Role
from app.db.models.role_assignment import RoleAssignment
from app.repository.project import ProjectRepository

pytestmark = [pytest.mark.postgres, pytest.mark.asyncio(loop_scope="session")]
PROJECTS = "/api/v1/projects"


@pytest_asyncio.fixture(loop_scope="session")
async def catalogue(session_factory):
    acme, beta = Organization(name="Acme"), Organization(name="Beta")
    async with session_factory.begin() as session:
        session.add_all([acme, beta])
        await session.flush()
        dev = Project(name="Dev", organization_id=acme.id)
        prod = Project(name="Prod", organization_id=acme.id)
        beta_dev = Project(name="Dev", organization_id=beta.id)
        session.add_all([dev, prod, beta_dev])
    try:
        yield acme, beta, dev, prod, beta_dev
    finally:
        organization_ids = (acme.id, beta.id)
        async with session_factory.begin() as session:
            await session.execute(delete(RoleAssignment).where(RoleAssignment.organization_id.in_(organization_ids)))
            await session.execute(delete(Project).where(Project.organization_id.in_(organization_ids)))
            await session.execute(delete(Organization).where(Organization.id.in_(organization_ids)))


@pytest.fixture
def assign_viewer(session_factory):
    async def assign(account, project):
        async with session_factory.begin() as session:
            viewer = (
                await session.scalars(select(Role).where(Role.scope == RoleScope.PROJECT, Role.name == PROJECT_VIEWER))
            ).one()
            assert viewer.scope == RoleScope.PROJECT
            assert {permission.code for permission in viewer.permissions} == {PROJECT_READ}
            assignment = RoleAssignment(
                user_id=account.id, role_id=viewer.id, organization_id=project.organization_id, project_id=project.id
            )
            session.add(assignment)
        return assignment

    return assign


def project_json(project):
    return {"id": str(project.id), "organization_id": str(project.organization_id), "name": project.name}


@pytest.mark.usefixtures("concurrent_session_factory")
async def test_isolates_sibling_and_other_organization_and_revokes_same_session(
    api_client, account_factory, access_token_factory, session_factory, catalogue, assign_viewer
):
    acme, beta, dev, prod, beta_dev = catalogue
    account = await account_factory()
    assignment = await assign_viewer(account, dev)
    token = access_token_factory(account)
    api_client.cookies.set("access_token", token)

    response = await api_client.get(PROJECTS, params={"organization_id": acme.id})
    assert response.status_code == 200, response.text
    assert response.json() == {"data": [project_json(dev)], "count": 1}
    assert (await api_client.get(f"{PROJECTS}/{dev.id}")).json() == project_json(dev)
    assert (await api_client.get(PROJECTS, params={"organization_id": beta.id})).json() == {"data": [], "count": 0}
    for denied in (prod.id, beta_dev.id, uuid4()):
        response = await api_client.get(f"{PROJECTS}/{denied}")
        assert response.status_code == 404
        assert response.json()["error"] == "project_not_found"

    await assign_viewer(account, beta_dev)
    assert (await api_client.get(PROJECTS, params={"organization_id": beta.id})).json() == {
        "data": [project_json(beta_dev)],
        "count": 1,
    }

    async with session_factory.begin() as session:
        await session.execute(delete(RoleAssignment).where(RoleAssignment.id == assignment.id))

    assert api_client.cookies.get("access_token") == token
    assert (await api_client.get(PROJECTS, params={"organization_id": acme.id})).json() == {"data": [], "count": 0}
    assert (await api_client.get(f"{PROJECTS}/{dev.id}")).status_code == 404
    assert (await api_client.get(f"{PROJECTS}/{beta_dev.id}")).status_code == 200


async def test_project_pagination_counts_each_visible_project_once(
    api_client, account_factory, access_token_factory, session_factory, catalogue, assign_viewer
):
    acme, _, dev, prod, _ = catalogue
    account = await account_factory()
    await assign_viewer(account, dev)
    await assign_viewer(account, prod)
    api_client.cookies.set("access_token", access_token_factory(account))

    async with session_factory.begin() as session:
        viewer = (
            await session.scalars(select(Role).where(Role.scope == RoleScope.PROJECT, Role.name == PROJECT_VIEWER))
        ).one()
        other = Role(name="additional-project-viewer", scope=RoleScope.PROJECT, permissions=set(viewer.permissions))
        session.add(other)
        await session.flush()
        session.add(RoleAssignment(user_id=account.id, role_id=other.id, organization_id=acme.id, project_id=dev.id))

    for offset, data in enumerate(([project_json(dev)], [project_json(prod)], [])):
        response = await api_client.get(PROJECTS, params={"organization_id": acme.id, "limit": 1, "offset": offset})
        assert response.status_code == 200
        assert response.json() == {"data": data, "count": 2}


async def test_project_catalogue_lifecycle(
    api_client, account_factory, access_token_factory, session_factory, catalogue, assign_viewer
):
    acme, _, dev, _, _ = catalogue
    account = await account_factory()
    await assign_viewer(account, dev)
    api_client.cookies.set("access_token", access_token_factory(account))

    async def set_active(model, id_, active, deleted_at=None):
        async with session_factory.begin() as session:
            await session.execute(update(model).where(model.id == id_).values(active=active, deleted_at=deleted_at))

    async def assert_visible(visible):
        response = await api_client.get(PROJECTS, params={"organization_id": acme.id})
        assert response.json() == {"data": [project_json(dev)] if visible else [], "count": int(visible)}
        assert (await api_client.get(f"{PROJECTS}/{dev.id}")).status_code == (200 if visible else 404)

    await assert_visible(True)
    await set_active(Organization, acme.id, False)
    await assert_visible(False)
    await set_active(Project, dev.id, False)
    await set_active(Organization, acme.id, True)
    await assert_visible(False)
    await set_active(Project, dev.id, True)
    await assert_visible(True)
    await set_active(Organization, acme.id, False, deleted_at=datetime.now(UTC))
    await assert_visible(False)


async def test_scoped_constraints_and_platform_role_does_not_grant_project_read(
    api_client, account_factory, access_token_factory, session_factory, catalogue, assign_viewer
):
    acme, _, dev, _, beta_dev = catalogue
    admin = await account_factory(role=Roles.ADMIN)
    user = await account_factory()
    grant = await assign_viewer(user, dev)

    async def create_assignment(role_id, project_id):
        async with session_factory.begin() as session:
            session.add(
                RoleAssignment(user_id=user.id, role_id=role_id, organization_id=acme.id, project_id=project_id)
            )

    with pytest.raises(IntegrityError, match="fk_role_assignments_organization_project"):
        await create_assignment(grant.role_id, beta_dev.id)
    with pytest.raises(IntegrityError, match="uq_role_assignments_scope"):
        await create_assignment(grant.role_id, dev.id)
    async with session_factory.begin() as session:
        org_role = Role(name="test-organization-role", scope=RoleScope.ORGANIZATION)
        session.add(org_role)
        await session.flush()
    await create_assignment(org_role.id, None)
    with pytest.raises(IntegrityError, match="uq_role_assignments_scope"):
        await create_assignment(org_role.id, None)

    api_client.cookies.set("access_token", access_token_factory(admin))
    assert (await api_client.get(PROJECTS, params={"organization_id": acme.id})).json() == {"data": [], "count": 0}
    assert (await api_client.get(f"{PROJECTS}/{dev.id}")).status_code == 404
    assert (await api_client.get("/api/v1/applications")).status_code == 200
    response = await api_client.patch(f"/api/v1/users/{user.id}/role", json={"role": PROJECT_VIEWER})
    assert response.status_code == 422


async def test_read_request_requires_session_and_valid_ids(api_client, account_factory, access_token_factory):
    organization_id, project_id = uuid4(), uuid4()
    assert (await api_client.get(PROJECTS, params={"organization_id": organization_id})).status_code == 401
    assert (await api_client.get(f"{PROJECTS}/{project_id}")).status_code == 401
    account = await account_factory()
    api_client.cookies.set("access_token", access_token_factory(account))
    assert (await api_client.get(PROJECTS)).status_code == 422
    assert (await api_client.get(PROJECTS, params={"organization_id": "invalid"})).status_code == 422
    assert (await api_client.get(f"{PROJECTS}/invalid")).status_code == 422
    assert (
        await api_client.get(PROJECTS, params={"organization_id": organization_id, "limit": 1001})
    ).status_code == 422


async def test_catalogue_failure_is_not_a_successful_empty_result(
    api_client, account_factory, access_token_factory, mocker
):
    account = await account_factory()
    api_client.cookies.set("access_token", access_token_factory(account))
    failure = OperationalError(None, None, OSError("test catalogue unavailable"))
    mocker.patch.object(ProjectRepository, "list_readable", side_effect=failure)
    mocker.patch.object(ProjectRepository, "get_with_organization", side_effect=failure)

    responses = [
        await api_client.get(PROJECTS, params={"organization_id": uuid4()}),
        await api_client.get(f"{PROJECTS}/{uuid4()}"),
    ]
    for response in responses:
        assert response.status_code == 503
        assert response.json()["error"] == "project_catalogue_unavailable"


async def test_viewer_name_is_scoped_to_project(api_client, account_factory, access_token_factory, session_factory):
    admin = await account_factory(role=Roles.ADMIN)
    api_client.cookies.set("access_token", access_token_factory(admin))
    url = "/api/v1/roles"
    async with session_factory() as session:
        project_viewer_id = await session.scalar(
            select(Role.id).where(Role.scope == RoleScope.PROJECT, Role.name == PROJECT_VIEWER)
        )
    assert project_viewer_id is not None

    rejected = await api_client.put(f"{url}/{project_viewer_id}", json={"name": "renamed", "permissions": []})
    assert rejected.status_code == 403
    assert rejected.json()["error"] == "system_role_read_only"

    created = await api_client.post(url, json={"name": PROJECT_VIEWER, "permissions": []})
    assert created.status_code == 201, created.text
    custom_role_id = created.json()["id"]
    assert custom_role_id != project_viewer_id
    async with session_factory() as session:
        custom_role = await session.get(Role, custom_role_id)
        assert custom_role is not None and custom_role.scope == RoleScope.PLATFORM

    updated = await api_client.put(f"{url}/{custom_role_id}", json={"name": "renamed viewer", "permissions": []})
    assert updated.status_code == 200, updated.text
