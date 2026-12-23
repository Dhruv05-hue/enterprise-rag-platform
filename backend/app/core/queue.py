
from redis import Redis
from rq import Queue

from app.core.config import settings


# Synchronous Redis connection for RQ
queue_redis_connection = Redis.from_url(
    settings.redis_url,
    decode_responses=False
)


# Document ingestion queue
document_ingestion_queue = Queue(
    name="document-ingestion",
    connection=queue_redis_connection,
    default_timeout=1800
)
