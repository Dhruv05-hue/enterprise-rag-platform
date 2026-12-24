
from logging.config import fileConfig

from sqlalchemy import create_engine, pool, text
from alembic import context

from app.database.session import Base
from app.core.config import settings
import app.database.models


config = context.config


# Configure logging
if config.config_file_name is not None:
    fileConfig(config.config_file_name)


# Connect Alembic with our SQLAlchemy models
target_metadata = Base.metadata


def get_migration_database_url() -> str:
    """
    Select the database URL based on the Alembic -x argument.

    Default:
        Development database

    Explicit test target:
        Test database
    """

    database_target = context.get_x_argument(
        as_dictionary=True
    ).get("database", "development")

    if database_target == "test":
        url = settings.test_migration_database_url
        setting_name = "TEST_MIGRATION_DATABASE_URL"

    elif database_target == "development":
        url = settings.migration_database_url
        setting_name = "MIGRATION_DATABASE_URL"

    else:
        raise ValueError(
            f"Unsupported migration target: {database_target}"
        )

    if not url:
        raise ValueError(
            f"{setting_name} must be configured."
        )

    return url


def run_migrations_offline() -> None:
    """
    Run migrations without creating a database connection.
    """

    url = get_migration_database_url()

    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """
    Run migrations using a live database connection.
    """

    connectable = create_engine(
        get_migration_database_url(),
        poolclass=pool.NullPool,
    )

    try:
        with connectable.connect() as connection:

            # Verify the selected database before migration execution.
            database_identity = connection.execute(
                text(
                    "SELECT current_user, current_database()"
                )
            ).one()

            # Close the transaction opened by SQLAlchemy's
            # automatic transaction handling for the SELECT.
            connection.commit()

            print(
                "\nALEMBIC DATABASE TARGET:",
                database_identity,
                "\n"
            )

            context.configure(
                connection=connection,
                target_metadata=target_metadata,
                compare_type=True,
            )

            # Alembic now manages the migration transaction.
            with context.begin_transaction():
                context.run_migrations()

    finally:
        connectable.dispose()


if context.is_offline_mode():
    run_migrations_offline()

else:
    run_migrations_online()
