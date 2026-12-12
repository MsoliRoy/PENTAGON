import asyncio
from getpass import getpass

from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from pentagon.core.config import settings
from pentagon.core.security import hash_password
from pentagon.identity.models import (
    Organisation,
    OrganisationMembership,
    User,
    Workspace,
    WorkspaceMembership,
)


async def provision() -> None:
    database_url = settings.migration_database_url
    if not database_url:
        raise RuntimeError("Set MIGRATION_DATABASE_URL to the privileged migration connection.")

    email = input("Owner email: ").strip().lower()
    display_name = input("Owner display name: ").strip()
    password = getpass("Initial password (minimum 12 characters): ")
    confirmation = getpass("Confirm password: ")
    if password != confirmation:
        raise ValueError("Passwords do not match.")

    engine = create_async_engine(database_url, pool_pre_ping=True)
    sessions = async_sessionmaker(engine, expire_on_commit=False)

    try:
        async with sessions.begin() as session:
            existing = await session.scalar(select(User).where(User.email == email))
            if existing is not None:
                raise ValueError("A user with that email already exists.")

            user = User(
                email=email,
                display_name=display_name,
                password_hash=hash_password(password),
                is_platform_admin=True,
                is_active=True,
            )
            session.add(user)
            await session.flush()

            personal_org = Organisation(
                kind="personal",
                legal_name=f"{display_name} — Personal",
                slug=f"personal-{user.id.hex[:12]}",
            )
            group_org = Organisation(
                kind="group",
                legal_name="Roy AI Group",
                slug="roy-ai-group",
            )
            session.add_all([personal_org, group_org])
            await session.flush()

            personal_workspace = Workspace(
                organisation_id=personal_org.id,
                name="Executive Office",
                slug="executive-office",
                workspace_type="personal",
            )
            group_workspace = Workspace(
                organisation_id=group_org.id,
                name="Group Headquarters",
                slug="headquarters",
                workspace_type="headquarters",
            )
            session.add_all([personal_workspace, group_workspace])
            await session.flush()

            session.add_all(
                [
                    OrganisationMembership(
                        organisation_id=personal_org.id,
                        user_id=user.id,
                        role_key="owner",
                        status="active",
                    ),
                    OrganisationMembership(
                        organisation_id=group_org.id,
                        user_id=user.id,
                        role_key="owner",
                        status="active",
                    ),
                    WorkspaceMembership(
                        workspace_id=personal_workspace.id,
                        user_id=user.id,
                        role_key="owner",
                        status="active",
                    ),
                    WorkspaceMembership(
                        workspace_id=group_workspace.id,
                        user_id=user.id,
                        role_key="owner",
                        status="active",
                    ),
                ]
            )
        print("Owner provisioned with separate personal and group workspaces.")
        print("Store the credentials securely; public self-registration is intentionally disabled.")
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(provision())
