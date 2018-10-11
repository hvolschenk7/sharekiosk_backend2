import logging

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.schedulers.blocking import BlockingScheduler
from apscheduler.triggers.cron import CronTrigger
from apscheduler.triggers.interval import IntervalTrigger
from django.core.management.base import BaseCommand
from django_apscheduler.jobstores import DjangoJobStore, register_events

from ....registry.tasks import check_registry_connection, pull_holdings

logger = logging.getLogger(__name__)


def check_registry_connection_job():
    check_registry_connection.send()


def pull_holdings_job():
    pull_holdings.send(broker_id="A_TRADE")


class Command(BaseCommand):
    help = "Runs apscheduler."

    def handle(self, *args, **options):
        scheduler = BlockingScheduler()
        BackgroundScheduler()
        scheduler.add_jobstore(DjangoJobStore(), "default")

        scheduler.add_job(
            check_registry_connection_job,
            trigger=IntervalTrigger(seconds=60),
            id="check_registry_connection",
            max_instances=1,
            replace_existing=True,
        )
        logger.info("Added job 'check_registry_connection'.")

        scheduler.add_job(
            pull_holdings_job,
            trigger=CronTrigger(day_of_week="mon-fri", hour=9, minute=45),
            id="pull_holdings",
            max_instances=1,
            replace_existing=True,
        )
        logger.info("Added job 'pull holdings'.")

        register_events(scheduler)
        # scheduler.add_listener(_EventManager(result_storage))

        try:

            logger.info("Starting scheduler...")
            scheduler.start()
        except KeyboardInterrupt:
            logger.info("Stopping scheduler...")
            scheduler.shutdown()
            logger.info("Scheduler shut down successfully!")
