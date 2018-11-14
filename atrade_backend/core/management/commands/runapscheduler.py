import logging

from django_dramatiq.tasks import delete_old_tasks

from apscheduler.schedulers.blocking import BlockingScheduler
from apscheduler.triggers.cron import CronTrigger
from django.core.management.base import BaseCommand
from django_apscheduler.jobstores import DjangoJobStore, register_events

from ....registry.tasks import (
    check_registry_connection,
    pull_holdings,
    get_transactions,
)

logger = logging.getLogger(__name__)


def check_registry_connection_job():
    check_registry_connection.send()


def pull_holdings_job():
    pull_holdings.send_with_options(kwargs={"broker_id": "A_TRADE"}, log_failures=True)


def get_transactions_job():
    get_transactions.send_with_options(
        kwargs={"broker_id": "A_TRADE"}, log_failures=True
    )


def daily_jobs():
    """
    Maintenance jobs to be run weekly.
    """
    # Delete django_dramatiq task history older than 7 days.
    delete_old_tasks.send_with_options(max_task_age=10080, log_failures=True)


class Command(BaseCommand):
    help = "Runs apscheduler."

    def handle(self, *args, **options):
        scheduler = BlockingScheduler()
        scheduler.add_jobstore(DjangoJobStore(), "default")

        scheduler.add_job(
            check_registry_connection_job,
            trigger=CronTrigger(
                day_of_week="mon-fri", hour="6-22", minute="*"
            ),  # Every minute 06:00 - 22:00 on weekdays
            id="check_registry_connection",
            max_instances=1,
            replace_existing=True,
        )
        logger.info("Added job 'check_registry_connection'.")

        scheduler.add_job(
            pull_holdings_job,
            trigger=CronTrigger(
                day_of_week="mon-fri", hour="8", minute="10"
            ),  # 8:10 on weekdays
            id="pull_holdings",
            max_instances=1,
            replace_existing=True,
        )
        logger.info("Added job 'pull_holdings'.")

        scheduler.add_job(
            get_transactions_job,
            trigger=CronTrigger(
                day_of_week="mon-fri", hour="8", minute="10"
            ),  # 8:10 on weekdays
            id="get_transactions",
            max_instances=1,
            replace_existing=True,
        )
        logger.info("Added job 'get_transactions'.")

        scheduler.add_job(
            daily_jobs,
            trigger=CronTrigger(
                day_of_week="fri", hour="20", minute="30"
            ),  # 20:30 on Fridays after the market closes.
            id="weekly_jobs",
            max_instances=1,
            replace_existing=True,
        )
        logger.info("Added daily jobs: 'delete_old_tasks'.")

        register_events(scheduler)

        try:

            logger.info("Starting scheduler...")
            scheduler.start()
        except KeyboardInterrupt:
            logger.info("Stopping scheduler...")
            scheduler.shutdown()
            logger.info("Scheduler shut down successfully!")
