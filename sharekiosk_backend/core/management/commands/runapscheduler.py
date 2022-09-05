import logging

from django_dramatiq.tasks import delete_old_tasks

from apscheduler.schedulers.blocking import BlockingScheduler
from apscheduler.triggers.cron import CronTrigger
from django.core.management.base import BaseCommand
from django_apscheduler.jobstores import DjangoJobStore

from sharekiosk_backend.core import tasks as core_tasks
from sharekiosk_backend.registry import tasks as registry_tasks
from sharekiosk_backend.market import tasks as market_tasks
from sharekiosk_backend.clients.tasks import send_outstanding_documentation_notification

logger = logging.getLogger(__name__)


def check_registry_connection_job():
    registry_tasks.check_registry_connection.send()


def check_mds_connection_job():
    market_tasks.check_mds_connection.send()


def check_oms_connection_job():
    market_tasks.check_oms_connection.send()


def get_registry_records_job():
    registry_tasks.get_registry_records.send()


def sync_pending_clients_job():
    registry_tasks.sync_pending_clients.send_with_options()


def send_email_on_outstanding_documentation_job():
    send_outstanding_documentation_notification()


def weekly_jobs():
    """
    Maintenance jobs to be run weekly.
    """
    # Delete django_dramatiq task history older than 7 days.
    delete_old_tasks.send_with_options(kwargs={"max_task_age": 604_800})

    # Delete apscheduler job execution history older than 7 days.
    core_tasks.delete_old_job_executions.send_with_options(kwargs={"max_age": 604_800})


class Command(BaseCommand):
    help = "Runs apscheduler."

    def handle(self, *args, **options):
        scheduler = BlockingScheduler()
        scheduler.add_jobstore(DjangoJobStore(), "default")

        scheduler.add_job(
            check_registry_connection_job,
            trigger=CronTrigger(
                day_of_week="mon-fri", hour="6-23", minute="*"
            ),  # Every minute on weekdays between 6am and 11:59 pm
            id="check_registry_connection",
            max_instances=1,
            replace_existing=True,
        )
        logger.info("Added job 'check_registry_connection'.")

        scheduler.add_job(
            check_mds_connection_job,
            trigger=CronTrigger(
                day_of_week="mon-fri", hour="6-17", minute="*"
            ),  # Every minute on weekdays between 6am and 5:59 pm
            id="check_mds_connection",
            max_instances=1,
            replace_existing=True,
        )
        logger.info("Added job 'check_mds_connection'.")

        scheduler.add_job(
            check_oms_connection_job,
            trigger=CronTrigger(
                day_of_week="mon-fri", hour="6-17", minute="*"
            ),  # Every minute on weekdays between 6am and 5:59 pm
            id="check_oms_connection",
            max_instances=1,
            replace_existing=True,
        )
        logger.info("Added job 'check_oms_connection'.")

        scheduler.add_job(
            get_registry_records_job,
            trigger=CronTrigger(
                day_of_week="mon-fri", hour="19", minute="40"
            ),  # 19:40 on weekdays
            id="get_registry_records",
            max_instances=1,
            replace_existing=True,
        )
        logger.info("Added job 'get_registry_records'.")

        scheduler.add_job(
            weekly_jobs,
            trigger=CronTrigger(
                day_of_week="fri", hour="20", minute="30"
            ),  # 20:30 on Fridays after the market closes.
            id="weekly_jobs",
            max_instances=1,
            replace_existing=True,
        )
        logger.info("Added weekly jobs: 'delete_old_tasks'.")

        scheduler.add_job(
            sync_pending_clients_job,
            trigger=CronTrigger(
                day_of_week="mon-fri", hour="7-16", minute="*/30"
            ),  # Every 30 minutes on weekdays between 7am and 4:30 pm
            id="sync_pending_clients_job",
            max_instances=1,
            replace_existing=True,
        )
        logger.info("Added job 'sync_pending_clients_job'.")

        # scheduler.add_job(
        #     send_email_on_outstanding_documentation_job,
        #     trigger=CronTrigger(
        #         day_of_week="mon", hour="08", minute="30"
        #     ),  # 08:30 on Mondays.
        #     id="send_email_on_outstanding_documentation_job",
        #     max_instances=1,
        #     replace_existing=True,
        # )
        # logger.info("Added job 'send_outstanding_documentation_job'.")
        #
        # scheduler.add_job(
        #     send_email_on_outstanding_documentation_job,
        #     trigger=CronTrigger(
        #         day_of_week="wed", hour="08", minute="30"
        #     ),  # 08:30 on Wednesdays.
        #     id="send_email_on_outstanding_documentation_job",
        #     max_instances=1,
        #     replace_existing=True,
        # )
        # logger.info("Added job 'send_outstanding_documentation_job'.")
        #
        # scheduler.add_job(
        #     send_email_on_outstanding_documentation_job,
        #     trigger=CronTrigger(
        #         day_of_week="fri", hour="08", minute="30"
        #     ),  # 08:30 on Fridays.
        #     id="send_email_on_outstanding_documentation_job",
        #     max_instances=1,
        #     replace_existing=True,
        # )
        # logger.info("Added job 'send_outstanding_documentation_job'.")
        #
        scheduler.add_job(
            send_email_on_outstanding_documentation_job,
            trigger=CronTrigger(
                day_of_week="mon-fri", hour="7-23", minute="*/50"
            ),  # Everday from 7 to 5 after 20 mins
            id="send_email_on_outstanding_documentation_job",
            max_instances=1,
            replace_existing=True,
        )
        logger.info("Added trial job 'send_outstanding_documentation_job'.")

        try:

            logger.info("Starting scheduler...")
            scheduler.start()
        except KeyboardInterrupt:
            logger.info("Stopping scheduler...")
            scheduler.shutdown()
            logger.info("Scheduler shut down successfully!")
