import dramatiq


def test_logging_middleware_logs_failures(transactional_db, broker, worker, caplog):
    @dramatiq.actor(max_retries=0)
    def do_work():
        raise RuntimeError("Some random exception!")

    do_work.send()

    broker.join(do_work.queue_name)
    worker.join()

    assert "Dramatiq task" not in caplog.text


def test_logging_middleware_ignores_general_failures(
    transactional_db, broker, worker, caplog
):
    @dramatiq.actor(max_retries=0)
    def do_work():
        raise RuntimeError("Some random exception!")

    do_work.send_with_options(log_failures=True)

    broker.join(do_work.queue_name)
    worker.join()

    assert "Dramatiq task" in caplog.text
