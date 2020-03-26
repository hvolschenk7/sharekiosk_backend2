import logging

import dramatiq


def test_logging_middleware_logs_failures(transactional_db, broker, worker, caplog):
    @dramatiq.actor(max_retries=0)
    def do_work():
        raise RuntimeError("Some random exception!")

    # It appears that caplog only monitors the 'root' log. Ensure that our logger will propagate messages.
    logger = logging.getLogger("bitmule")
    logger.propagate = True

    do_work.send()

    broker.join(do_work.queue_name)
    worker.join()

    assert "Dramatiq task" in caplog.text
