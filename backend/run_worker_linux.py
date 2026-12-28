import logging

from rq import Worker

from app.core.logging_config import setup_logging
from app.core.queue import (
    document_ingestion_queue,
    queue_redis_connection,
)


setup_logging()

logger = logging.getLogger(__name__)


def start_worker():
    worker = Worker(
        queues=[document_ingestion_queue],
        connection=queue_redis_connection,
    )

    logger.info(
        "Starting Enterprise RAG Linux document worker",
        extra={
            "worker_type": "Worker",
            "queue": "document-ingestion",
        },
    )

    worker.work(with_scheduler=True)


if __name__ == "__main__":
    start_worker()