
import json
from unittest.mock import AsyncMock

import pytest
from redis.exceptions import RedisError

from app.ingestion import cache_service


@pytest.mark.anyio
async def test_cache_response_successful_write(monkeypatch):

    mock_redis = AsyncMock()
    monkeypatch.setattr(cache_service, "redis_client", mock_redis)

    response = {
        "answer": "Artificial intelligence is transforming healthcare.",
        "citations": [],
        "insufficient_context": False,
    }

    await cache_service.cache_rag_response(
        cache_key="rag:test:write",
        response=response,
        ttl_seconds=300,
    )

    mock_redis.set.assert_awaited_once_with(
        "rag:test:write",
        json.dumps(response),
        ex=300,
    )


@pytest.mark.anyio
async def test_cache_response_successful_read(monkeypatch):

    mock_redis = AsyncMock()

    expected_response = {
        "answer": "Cache read successful.",
        "citations": [],
        "insufficient_context": False,
    }

    mock_redis.get.return_value = json.dumps(expected_response)

    monkeypatch.setattr(cache_service, "redis_client", mock_redis)

    result = await cache_service.get_cached_rag_response(
        "rag:test:read"
    )

    assert result == expected_response
    mock_redis.get.assert_awaited_once_with("rag:test:read")


@pytest.mark.anyio
async def test_cache_miss_returns_none(monkeypatch):

    mock_redis = AsyncMock()
    mock_redis.get.return_value = None

    monkeypatch.setattr(cache_service, "redis_client", mock_redis)

    result = await cache_service.get_cached_rag_response(
        "rag:test:missing"
    )

    assert result is None


@pytest.mark.anyio
async def test_invalid_json_is_deleted(monkeypatch):

    mock_redis = AsyncMock()
    mock_redis.get.return_value = "{invalid-json"

    monkeypatch.setattr(cache_service, "redis_client", mock_redis)

    result = await cache_service.get_cached_rag_response(
        "rag:test:corrupted"
    )

    assert result is None

    mock_redis.delete.assert_awaited_once_with(
        "rag:test:corrupted"
    )


@pytest.mark.anyio
async def test_redis_read_failure_returns_none(monkeypatch):

    mock_redis = AsyncMock()
    mock_redis.get.side_effect = RedisError("Redis unavailable")

    monkeypatch.setattr(cache_service, "redis_client", mock_redis)

    result = await cache_service.get_cached_rag_response(
        "rag:test:failure"
    )

    assert result is None


@pytest.mark.anyio
async def test_redis_write_failure_does_not_crash(monkeypatch):

    mock_redis = AsyncMock()
    mock_redis.set.side_effect = RedisError("Redis unavailable")

    monkeypatch.setattr(cache_service, "redis_client", mock_redis)

    await cache_service.cache_rag_response(
        cache_key="rag:test:write-failure",
        response={"answer": "Test"},
    )

    mock_redis.set.assert_awaited_once()


def test_cache_key_normalizes_question():

    key_one = cache_service.build_rag_cache_key(
        question="  What is   RAG? ",
        document_id=10,
        document_sha256="abc123",
        user_id=5,
        organization_id=2,
    )

    key_two = cache_service.build_rag_cache_key(
        question="What is RAG?",
        document_id=10,
        document_sha256="abc123",
        user_id=5,
        organization_id=2,
    )

    assert key_one == key_two


def test_cache_key_separates_users():

    key_one = cache_service.build_rag_cache_key(
        question="What is RAG?",
        document_id=10,
        document_sha256="abc123",
        user_id=5,
        organization_id=2,
    )

    key_two = cache_service.build_rag_cache_key(
        question="What is RAG?",
        document_id=10,
        document_sha256="abc123",
        user_id=6,
        organization_id=2,
    )

    assert key_one != key_two


def test_cache_key_separates_organizations():

    key_one = cache_service.build_rag_cache_key(
        question="What is RAG?",
        document_id=10,
        document_sha256="abc123",
        user_id=5,
        organization_id=2,
    )

    key_two = cache_service.build_rag_cache_key(
        question="What is RAG?",
        document_id=10,
        document_sha256="abc123",
        user_id=5,
        organization_id=3,
    )

    assert key_one != key_two
