import logging

from django_dramatiq.tasks import delete_old_tasks

from apscheduler.schedulers.blocking import BlockingScheduler
from apscheduler.triggers.cron import CronTrigger
from django.core.management.base import BaseCommand
from django_apscheduler.jobstores import DjangoJobStore
from django.utils import timezone

from sharekiosk_backend.core import tasks as core_tasks
from sharekiosk_backend.registry import tasks as registry_tasks
from sharekiosk_backend.market import tasks as market_tasks
from sharekiosk_backend.market.models import PublicHoliday
from sharekiosk_backend.clients import tasks as client_tasks

logger = logging.getLogger(__name__)
_scheduler = None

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
    client_tasks.send_outstanding_documentation_notification.send()


def check_services_statuses_job():
    core_tasks.get_services_status.send()

def check_and_stop_for_holiday_job():
    core_tasks.scheduled_holiday_service_stop.send()

def daily_holiday_scheduler_job():
    """Checks if today is a public holiday and dynamically schedules the minute-by-minute job if it is."""
    global _scheduler
    now = timezone.localtime()
    today = now.date()
    holiday = PublicHoliday.objects.filter(date=today).first()

    if holiday:
        _scheduler.add_job(
            check_and_stop_for_holiday_job,
            trigger=CronTrigger(
                day_of_week="mon-fri", hour="8-18", minute="*"
                # Every minute on weekdays between 8am and 5:59 pm
            ),
            id="check_and_stop_for_holiday_job",
            max_instances=1,
            replace_existing=True,
        )
    else:
        pass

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
        global _scheduler
        _scheduler = BlockingScheduler()
        _scheduler.add_jobstore(DjangoJobStore(), "default")

        _scheduler.add_job(
            check_registry_connection_job,
            trigger=CronTrigger(
                day_of_week="mon-fri", hour="6-23", minute="*"
            ),  # Every minute on weekdays between 6am and 11:59 pm
            id="check_registry_connection",
            max_instances=1,
            replace_existing=True,
        )
        logger.info("Added job 'check_registry_connection'.")

        _scheduler.add_job(
            check_mds_connection_job,
            trigger=CronTrigger(
                day_of_week="mon-fri", hour="6-17", minute="*"
            ),  # Every minute on weekdays between 6am and 5:59 pm
            id="check_mds_connection",
            max_instances=1,
            replace_existing=True,
        )
        logger.info("Added job 'check_mds_connection'.")

        _scheduler.add_job(
            check_oms_connection_job,
            trigger=CronTrigger(
                day_of_week="mon-fri", hour="6-17", minute="*"
            ),  # Every minute on weekdays between 6am and 5:59 pm
            id="check_oms_connection",
            max_instances=1,
            replace_existing=True,
        )
        logger.info("Added job 'check_oms_connection'.")

        _scheduler.add_job(
            get_registry_records_job,
            trigger=CronTrigger(
                day_of_week="mon-fri", hour="*"
            ),  # Every hour on weekdays
            id="get_registry_records",
            max_instances=1,
            replace_existing=True,
        )
        logger.info("Added job 'get_registry_records'.")

        _scheduler.add_job(
            weekly_jobs,
            trigger=CronTrigger(
                day_of_week="fri", hour="20", minute="30"
            ),  # 20:30 on Fridays after the market closes.
            id="weekly_jobs",
            max_instances=1,
            replace_existing=True,
        )
        logger.info("Added weekly jobs: 'delete_old_tasks'.")

        _scheduler.add_job(
            sync_pending_clients_job,
            trigger=CronTrigger(
                day_of_week="mon-fri", hour="7-16", minute="*/30"
            ),  # Every 30 minutes on weekdays between 7am and 4:30 pm
            id="sync_pending_clients_job",
            max_instances=1,
            replace_existing=True,
        )
        logger.info("Added job 'sync_pending_clients_job'.")

        _scheduler.add_job(
            send_email_on_outstanding_documentation_job,
            trigger=CronTrigger(
                day_of_week="wed", hour="08", minute="30"
            ),  # 08:30 on Wednesdays.
            id="send_email_on_outstanding_documentation_job",
            max_instances=1,
            replace_existing=True,
        )
        logger.info("Added job 'send_outstanding_documentation_job'.")

        _scheduler.add_job(
            check_services_statuses_job,
            trigger=CronTrigger(
                day_of_week="mon-fri", hour="8-18", minute="*"
            ),  # Every minute on weekdays between 8am and 5:59 pm
            id="check_services_statuses_job",
            max_instances=1,
            replace_existing=True,
        )
        logger.info("Added job 'check_services_statuses_job'.")

        _scheduler.add_job(
            daily_holiday_scheduler_job,
            trigger=CronTrigger(
                day_of_week="mon-fri", hour="08", minute="45"
            ),  # Run once at 8:45 AM to schedule the day's tasks
            id="daily_holiday_scheduler_job",
            max_instances=1,
            replace_existing=True,
        )
        logger.info("Added job 'daily_holiday_scheduler_job'.")

        try:
            logger.info("Starting scheduler...")
            _scheduler.start()
        except KeyboardInterrupt:
            logger.info("Stopping scheduler...")
            _scheduler.shutdown()
            logger.info("Scheduler shut down successfully!")
