import pytest
from redis import Redis
from sqlalchemy import text

from app.core.config import settings
from app.database.session import TestSessionLocal, test_engine


@pytest.fixture
def test_db_session():
    """
    Provides a database session connected exclusively
    to the isolated test database.
    """

    with test_engine.connect() as connection:
        database_name = connection.execute(
            text("SELECT current_database()")
        ).scalar_one()

    if database_name != "enterprise_rag_test":
        raise RuntimeError(
            f"Unsafe database connection: {database_name}"
        )

    db = TestSessionLocal()

    try:
        yield db
    finally:
        db.rollback()
        db.close()


@pytest.fixture
def test_session_factory():
    """
    Provides independent database sessions.
    Useful for multithreaded integration tests.
    """

    with test_engine.connect() as connection:
        database_name = connection.execute(
            text("SELECT current_database()")
        ).scalar_one()

    if database_name != "enterprise_rag_test":
        raise RuntimeError(
            f"Unsafe database connection: {database_name}"
        )

    return TestSessionLocal


@pytest.fixture
def test_redis_client():
    """
    Provides a Redis connection exclusively to logical DB 1.
    """

    client = Redis.from_url(
        settings.test_redis_url,
        decode_responses=False
    )

    database_number = client.connection_pool.connection_kwargs.get("db")

    if database_number != 1:
        client.close()
        raise RuntimeError(
            f"Unsafe Redis database: {database_number}"
        )

    try:
        client.ping()
        yield client
    finally:
        client.close()