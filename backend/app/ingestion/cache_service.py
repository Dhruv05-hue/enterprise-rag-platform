import hashlib
import json
import logging

from redis.exceptions import RedisError

from app.core.redis_client import redis_client

RAG_PIPELINE_VERSION = "v1"


def build_rag_cache_key(
    question: str,
    document_id: int,
    document_sha256: str,
    user_id: int,
    organization_id: int | None,
) -> str:

    normalized_question = " ".join(question.strip().split())

    question_hash = hashlib.sha256(
        normalized_question.encode("utf-8")
    ).hexdigest()

    organization_scope = (
        f"org-{organization_id}"
        if organization_id is not None
        else "personal"
    )

    return (
        f"rag:{RAG_PIPELINE_VERSION}:"
        f"{organization_scope}:"
        f"doc-{document_id}:"
        f"content-{document_sha256}:"
        f"user-{user_id}:"
        f"question-{question_hash}"
    )

logger = logging.getLogger(__name__)


async def get_cached_rag_response(cache_key: str) -> dict | None:

    try:
        cached_data = await redis_client.get(cache_key)

        if cached_data is None:
            return None

        return json.loads(cached_data)

    except json.JSONDecodeError:
        logger.exception("Invalid JSON found in RAG cache.")
        try:
            await redis_client.delete(cache_key)
        except RedisError:
            logger.exception("Failed to delete invalid RAG cache entry.")
        return None

    except RedisError:
        logger.exception("Redis cache read failed.")
        return None


async def cache_rag_response(
    cache_key: str,
    response: dict,
    ttl_seconds: int = 300,
) -> None:

    try:
        cached_data = json.dumps(response)

        await redis_client.set(
            cache_key,
            cached_data,
            ex=ttl_seconds
        )

    except (RedisError, TypeError, ValueError):
        logger.exception("Failed to store RAG response in cache.")