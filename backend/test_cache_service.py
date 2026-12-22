
import asyncio

from app.core.redis_client import redis_client
from app.ingestion.cache_service import (
    get_cached_rag_response,
    cache_rag_response,
)


async def test_cache():

    test_key = "rag:test:cache-write"

    expected_response = {
        "answer": "Cache write test successful.",
        "citations": [],
        "insufficient_context": False
    }

    try:
        # Test 1: Write response to Redis
        await cache_rag_response(
            cache_key=test_key,
            response=expected_response,
            ttl_seconds=10
        )

        print("Cache write:", await redis_client.exists(test_key) == 1)

        # Test 2: Read the stored response
        result = await get_cached_rag_response(test_key)

        print("Cache read:", result == expected_response)

        # Test 3: Check TTL
        ttl = await redis_client.ttl(test_key)

        print("TTL configured:", 0 < ttl <= 10)
        print("Remaining TTL:", ttl)

    finally:
        await redis_client.delete(test_key)
        await redis_client.aclose()


if __name__ == "__main__":
    asyncio.run(test_cache())
