from datetime import UTC, datetime
from uuid import UUID, uuid4

import pytest
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.constants import Roles, RoleScope
from app.db.models.organization import Organization
from app.db.models.project import Project
from app.db.models.role import Role
from app.db.models.role_assignment import RoleAssignment
from app.db.models.user import User
from app.repository.role_assignment import RoleAssignmentRepository

pytestmark = [pytest.mark.postgres, pytest.mark.asyncio(loop_scope="session")]
ORGANIZATIONS = "/api/v1/organizations"


@pytest.mark.usefixtures("concurrent_session_factory")
async def test_create_organization_commits_with_scoped_admin_assignment(
    api_client, account_factory, access_token_factory, session_factory
):
    creator = await account_factory()
    other = await account_factory()
    api_client.cookies.set("access_token", access_token_factory(creator))
    assert (await api_client.get(ORGANIZATIONS)).json() == {"data": [], "count": 0}
    created = await api_client.post(ORGANIZATIONS, json={"name": "  Acme  "})
    assert created.status_code == 201, created.text
    item = created.json()
    organization_id = UUID(item["id"])

    try:
        assert item == {"id": str(organization_id), "name": "Acme"}
        async with session_factory() as session:
            assignment = (
                await session.execute(
                    select(RoleAssignment, Role)
                    .join(Role, Role.id == RoleAssignment.role_id)
                    .where(RoleAssignment.organization_id == organization_id)
                )
            ).one()
            grant, role = assignment
            assert (grant.user_id, grant.project_id, role.scope, role.name) == (
                creator.id,
                None,
                RoleScope.ORGANIZATION,
                Roles.ADMIN,
            )
            assert await session.scalar(select(User.role_id).where(User.id == creator.id)) == creator.role_id

        assert (await api_client.get(ORGANIZATIONS)).json() == {"data": [item], "count": 1}
        api_client.cookies.set("access_token", access_token_factory(other))
        assert (await api_client.get(ORGANIZATIONS)).json() == {"data": [], "count": 0}
    finally:
        async with session_factory.begin() as session:
            await session.execute(delete(RoleAssignment).where(RoleAssignment.organization_id == organization_id))
            await session.execute(delete(Organization).where(Organization.id == organization_id))


async def test_list_organizations_filters_assignments_and_lifecycle(
    api_client, account_factory, access_token_factory, session_factory
):
    user = await account_factory()
    other = await account_factory()
    api_client.cookies.set("access_token", access_token_factory(user))

    async with session_factory.begin() as session:
        admin_id = await session.scalar(
            select(Role.id).where(Role.scope == RoleScope.ORGANIZATION, Role.name == Roles.ADMIN)
        )
        assert admin_id is not None
        viewer = Role(name=f"test-project-viewer-{uuid4().hex[:12]}", scope=RoleScope.PROJECT)
        session.add(viewer)
        await session.flush()
        acme = Organization(name="Acme")
        beta = Organization(name="Beta")
        foreign = Organization(name="Another account's organization")
        inactive = Organization(name="Inactive organization", active=False)
        deleted = Organization(name="Deleted organization", active=False, deleted_at=datetime.now(UTC))
        disabled_only = Organization(name="Only disabled projects")
        deleted_only = Organization(name="Only deleted projects")
        session.add_all([acme, beta, foreign, inactive, deleted, disabled_only, deleted_only])
        await session.flush()

        projects = [
            Project(name="Dev", organization_id=beta.id),
            Project(name="Prod", organization_id=beta.id),
            Project(name="Dev", organization_id=inactive.id),
            Project(name="Disabled", organization_id=disabled_only.id, active=False),
            Project(name="Deleted", organization_id=deleted_only.id, active=False, deleted_at=datetime.now(UTC)),
        ]
        session.add_all(projects)
        await session.flush()
        session.add_all(
            [
                RoleAssignment(user_id=user.id, role_id=admin_id, organization_id=acme.id),
                RoleAssignment(user_id=other.id, role_id=admin_id, organization_id=foreign.id),
                RoleAssignment(user_id=user.id, role_id=admin_id, organization_id=deleted.id),
            ]
        )
        session.add_all(
            [
                RoleAssignment(
                    user_id=user.id, role_id=viewer.id, organization_id=project.organization_id, project_id=project.id
                )
                for project in projects
            ]
        )

    response = await api_client.get(ORGANIZATIONS)
    assert response.status_code == 200, response.text
    assert response.json() == {
        "data": [{"id": str(acme.id), "name": "Acme"}, {"id": str(beta.id), "name": "Beta"}],
        "count": 2,
    }


@pytest.mark.usefixtures("concurrent_session_factory")
async def test_create_rolls_back_when_admin_assignment_fails(
    api_client, account_factory, access_token_factory, session_factory, mocker
):
    creator = await account_factory()
    api_client.cookies.set("access_token", access_token_factory(creator))
    name = f"Rollback {uuid4()}"
    assign = RoleAssignmentRepository.assign_organization
    attempted_ids = []

    async def fail_assignment(repository, *, user_id, role_id, organization_id):
        session: AsyncSession = repository.session
        assert await session.get(Organization, organization_id) is not None
        attempted_ids.append(organization_id)
        # Enforce an actual database failure after the organization was inserted.
        await assign(repository, user_id=user_id, role_id=-1, organization_id=organization_id)

    mocker.patch.object(RoleAssignmentRepository, "assign_organization", autospec=True, side_effect=fail_assignment)
    response = await api_client.post(ORGANIZATIONS, json={"name": name})
    assert response.status_code == 500, response.text
    [attempted_id] = attempted_ids
    async with session_factory() as session:
        assert await session.get(Organization, attempted_id) is None
        assert (
            await session.scalar(select(RoleAssignment.id).where(RoleAssignment.organization_id == attempted_id))
            is None
        )
    assert (await api_client.get(ORGANIZATIONS)).json() == {"data": [], "count": 0}


@pytest.mark.parametrize(("active", "email_confirmed"), [(False, True), (True, False)])
async def test_organizations_require_active_verified_account(
    api_client, account_factory, access_token_factory, active, email_confirmed
):
    account = await account_factory(active=active, email_confirmed=email_confirmed)
    api_client.cookies.set("access_token", access_token_factory(account))
    assert (await api_client.get(ORGANIZATIONS)).status_code == 403
    assert (await api_client.post(ORGANIZATIONS, json={"name": "Acme"})).status_code == 403


async def test_organizations_require_session_and_validate_create_payload(
    api_client, account_factory, access_token_factory
):
    assert (await api_client.get(ORGANIZATIONS)).status_code == 401
    assert (await api_client.post(ORGANIZATIONS, json={"name": "Acme"})).status_code == 401
    account = await account_factory()
    api_client.cookies.set("access_token", access_token_factory(account))
    for payload in ({}, {"name": " \t "}, {"name": "Acme", "role_id": 1}):
        assert (await api_client.post(ORGANIZATIONS, json=payload)).status_code == 422
    assert (await api_client.get(ORGANIZATIONS)).json() == {"data": [], "count": 0}
