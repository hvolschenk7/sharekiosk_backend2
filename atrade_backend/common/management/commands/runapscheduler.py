from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.schedulers.blocking import BlockingScheduler
from apscheduler.triggers.interval import IntervalTrigger
from django.core.management.base import BaseCommand
from django_apscheduler.jobstores import DjangoJobStore, register_events, register_job

from ....registry.tasks import check_registry_connection, pull_holdings


def check_registry_connection_job():
    check_registry_connection.send()


def pull_holdings_job():
    pull_holdings.send()


class Command(BaseCommand):
    help = "Runs apscheduler."

    def handle(self, *args, **options):
        scheduler = BlockingScheduler()
        BackgroundScheduler()
        scheduler.add_jobstore(DjangoJobStore(), "default")

        scheduler.add_job(
            check_registry_connection_job,
            trigger=IntervalTrigger(seconds=5),
            id="check_registry_connection",
            max_instances=1,
            replace_existing=True
        )
        print("Added job 'check_registry_connection'.")
        # register_events(scheduler)
        # scheduler.add_listener(_EventManager(result_storage))

        try:
            print("Starting scheduler...")
            scheduler.start()
        except KeyboardInterrupt:
            print("Stopping scheduler...")
            scheduler.shutdown()
            print("Scheduler shut down successfully!")
