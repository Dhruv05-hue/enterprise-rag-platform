
import logging
import signal
import threading

from sqlalchemy import text

from app.database.session import engine
from app.workers.recovery_dispatcher import (
    recover_queued_jobs,
    recover_stale_processing_jobs,
)


RECOVERY_INTERVAL = 60  # seconds

# A fixed application-specific PostgreSQL advisory lock key.
RECOVERY_LOCK_KEY = 741852963

stop_event = threading.Event()


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
)

logger = logging.getLogger(__name__)


def handle_shutdown(signum, frame):
    """Request a graceful dispatcher shutdown."""
    logger.info(
        "Shutdown signal received: %s",
        signum,
    )
    stop_event.set()


def run_recovery_dispatcher():
    logger.info("Starting Enterprise RAG recovery dispatcher...")
    logger.info("Recovery interval: %s seconds", RECOVERY_INTERVAL)

    lock_connection = None
    lock_acquired = False

    try:
        # Keep this connection open for the lifetime of the dispatcher.
        lock_connection = engine.connect()

        # Acquire a session-level PostgreSQL advisory lock.
        lock_acquired = lock_connection.execute(
            text("SELECT pg_try_advisory_lock(:lock_key)"),
            {"lock_key": RECOVERY_LOCK_KEY},
        ).scalar_one()

        lock_connection.commit()

        if not lock_acquired:
            logger.warning(
                "Another recovery dispatcher is already running. Exiting."
            )
            return

        logger.info("Recovery dispatcher acquired PostgreSQL advisory lock.")

        while not stop_event.is_set():

            # Verify that the connection holding the advisory lock
            # is still alive. Do not continue if the lock connection fails.
            lock_connection.execute(text("SELECT 1"))
            lock_connection.commit()

            logger.info("Starting recovery cycle...")

            try:
                recover_queued_jobs()
            except Exception:
                logger.exception("Queued-job recovery cycle failed.")

            try:
                recover_stale_processing_jobs()
            except Exception:
                logger.exception(
                    "Stale-processing recovery cycle failed."
                )

            logger.info("Recovery cycle finished.")

            # Wait interruptibly instead of using time.sleep().
            stop_event.wait(RECOVERY_INTERVAL)

    except Exception:
        logger.exception(
            "Recovery dispatcher encountered a fatal error."
        )

    finally:
        if lock_connection is not None:

            if lock_acquired:
                try:
                    lock_connection.execute(
                        text("SELECT pg_advisory_unlock(:lock_key)"),
                        {"lock_key": RECOVERY_LOCK_KEY},
                    )
                    lock_connection.commit()

                    logger.info(
                        "PostgreSQL advisory lock released."
                    )

                except Exception:
                    logger.exception(
                        "Could not explicitly release advisory lock. "
                        "Closing the connection will release it."
                    )

            lock_connection.close()

        logger.info("Recovery dispatcher shut down.")


if __name__ == "__main__":

    signal.signal(signal.SIGINT, handle_shutdown)
    signal.signal(signal.SIGTERM, handle_shutdown)

    run_recovery_dispatcher()
