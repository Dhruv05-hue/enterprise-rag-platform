
import logging

from rq import SimpleWorker
from rq.timeouts import TimerDeathPenalty

from app.core.logging_config import setup_logging
from app.core.queue import (
    document_ingestion_queue,
    queue_redis_connection,
)

setup_logging()
logger = logging.getLogger(__name__)


class WindowsSimpleWorker(SimpleWorker):
    death_penalty_class = TimerDeathPenalty


def start_worker():
    worker = WindowsSimpleWorker(
        queues=[document_ingestion_queue],
        connection=queue_redis_connection,
    )

    logger.info(
        "Starting Enterprise RAG document worker",
        extra={
            "worker_type": "WindowsSimpleWorker",
            "queue": "document-ingestion",
        },
    )

    worker.work(with_scheduler=True)


if __name__ == "__main__":
    start_worker()
