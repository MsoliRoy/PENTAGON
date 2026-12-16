from logging.config import fileConfig

from alembic import context
from sqlalchemy import pool
from sqlalchemy.ext.asyncio import async_engine_from_config

from pentagon.core.config import (
    settings,
    validate_migration_database_credentials,
)
from pentagon.core.database import Base
from pentagon.governance import approval_models as approval_models  # noqa: F401
from pentagon.governance import models as governance_models  # noqa: F401
from pentagon.identity import models as identity_models  # noqa: F401
from pentagon.integrations import models as integration_models  # noqa: F401
from pentagon.runtime import models as runtime_models  # noqa: F401
from pentagon.work import models as work_models  # noqa: F401

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

database_url = settings.migration_database_url or settings.database_url
validate_migration_database_credentials(
    settings.migration_database_url,
    settings.database_url,
    settings.environment,
)
config.set_main_option("sqlalchemy.url", database_url.replace("%", "%%"))
target_metadata = Base.metadata


def run_migrations_offline() -> None:
    context.configure(
        url=database_url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
    )
    with context.begin_transaction():
        context.run_migrations()


def do_run_migrations(connection) -> None:
    context.configure(connection=connection, target_metadata=target_metadata, compare_type=True)
    with context.begin_transaction():
        context.run_migrations()


async def run_migrations_online() -> None:
    connectable = async_engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    async with connectable.connect() as connection:
        await connection.run_sync(do_run_migrations)
    await connectable.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    import asyncio

    asyncio.run(run_migrations_online())
