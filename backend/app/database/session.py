
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine, make_url
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from app.core.config import settings


# --------------------------------------------------
# Database connection pool configuration
# --------------------------------------------------

POOL_SIZE = 5
MAX_OVERFLOW = 5
POOL_TIMEOUT = 30
POOL_RECYCLE = 1800
CONNECT_TIMEOUT = 10

EXPECTED_TEST_DATABASE = "enterprise_rag_test"


def create_database_engine(database_url: str) -> Engine:
    """
    Create a SQLAlchemy engine with production-oriented
    connection pooling and connection health checks.
    """

    return create_engine(
        database_url,

        # Connection pool
        pool_size=POOL_SIZE,
        max_overflow=MAX_OVERFLOW,
        pool_timeout=POOL_TIMEOUT,
        pool_recycle=POOL_RECYCLE,

        # Connection reliability
        pool_pre_ping=True,

        # PostgreSQL connection timeout
        connect_args={
            "connect_timeout": CONNECT_TIMEOUT,
        },
    )


# --------------------------------------------------
# Application database
# --------------------------------------------------

engine = create_database_engine(settings.database_url)

SessionLocal = sessionmaker(
    bind=engine,
    autocommit=False,
    autoflush=False,
)


# --------------------------------------------------
# Test database
# --------------------------------------------------

test_engine: Engine | None = None
TestSessionLocal = None


# Never initialize test infrastructure in production.
# In development, initialize it when a test URL is configured.
# In testing, configuration validation requires TEST_DATABASE_URL.

if (
    settings.environment in ("development", "testing")
    and settings.test_database_url
):

    test_database_url = make_url(settings.test_database_url)

    if test_database_url.database != EXPECTED_TEST_DATABASE:
        raise RuntimeError(
            "Unsafe test database configuration. "
            f"Expected {EXPECTED_TEST_DATABASE}, "
            f"configured {test_database_url.database}."
        )

    test_engine = create_database_engine(
        settings.test_database_url
    )

    TestSessionLocal = sessionmaker(
        bind=test_engine,
        autocommit=False,
        autoflush=False,
    )


# --------------------------------------------------
# Test database verification
# --------------------------------------------------

def verify_test_database() -> None:
    """
    Verify that the test engine connects exclusively
    to the dedicated enterprise_rag_test database.

    This function performs an actual database connection.
    It should be called by the test setup, not during
    normal application startup.
    """

    if test_engine is None:
        raise RuntimeError(
            "Test database is unavailable. "
            "Configure TEST_DATABASE_URL and use a "
            "development or testing environment."
        )

    with test_engine.connect() as connection:

        database_name = connection.execute(
            text("SELECT current_database()")
        ).scalar_one()

        if database_name != EXPECTED_TEST_DATABASE:
            raise RuntimeError(
                "Unsafe test database connection. "
                f"Expected {EXPECTED_TEST_DATABASE}, "
                f"connected to {database_name}."
            )


# --------------------------------------------------
# Database session dependency
# --------------------------------------------------

def get_db():
    """
    Provide a database session and guarantee cleanup.

    Suitable for use as a FastAPI dependency.
    """

    db = SessionLocal()

    try:
        yield db
    finally:
        db.close()


# --------------------------------------------------
# Database shutdown
# --------------------------------------------------

def dispose_database_engines() -> None:
    """
    Dispose database connection pools during
    application shutdown.
    """

    engine.dispose()

    if test_engine is not None:
        test_engine.dispose()


# --------------------------------------------------
# Base class for database models
# --------------------------------------------------

class Base(DeclarativeBase):
    pass
