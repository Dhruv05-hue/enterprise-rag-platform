
from rq import SimpleWorker
from rq.timeouts import TimerDeathPenalty

from app.core.queue import (
    document_ingestion_queue,
    queue_redis_connection,
)


class WindowsSimpleWorker(SimpleWorker):
    death_penalty_class = TimerDeathPenalty


def start_worker():
    worker = WindowsSimpleWorker(
        queues=[document_ingestion_queue],
        connection=queue_redis_connection,
    )

    print("Starting Enterprise RAG document worker...")
    print("Worker type: WindowsSimpleWorker")
    print("Listening to queue: document-ingestion")

    worker.work(with_scheduler=True)


if __name__ == "__main__":
    start_worker()
