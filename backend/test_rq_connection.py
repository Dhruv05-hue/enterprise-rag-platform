from app.core.queue import (
    queue_redis_connection,
    document_ingestion_queue
)

try:
    response = queue_redis_connection.ping()

    print("Redis connection:", response)
    print("Queue name:", document_ingestion_queue.name)
    print("Queue length:", len(document_ingestion_queue))

finally:
    queue_redis_connection.close()