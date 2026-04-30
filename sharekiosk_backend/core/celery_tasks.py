import logging
import subprocess
import datetime
import os

from celery import shared_task
from django.conf import settings as django_settings
from django.utils import timezone
from django_celery_beat.models import PeriodicTask, CrontabSchedule

from .models import ServicesStatus, ServiceStatusLog
from sharekiosk_backend.auth.utils import get_system_user
from sharekiosk_backend.market.models import PublicHoliday

logger = logging.getLogger(__name__)


def check_service_state(service_name):
    """Check the service status via supervisorctl."""
    try:
        result = subprocess.run(
            ['sudo','supervisorctl', 'status', service_name],
            capture_output=True,
            text=True,
            timeout=10,
            check=False
        )
        if result.returncode == 0 or result.returncode == 3:
            output = result.stdout.strip().split('\n')
            if len(output) > 0:
                status_section = output[0].split()
                if len(status_section) >= 2:
                    return status_section[1]
        else:
            logger.error(f"Command failed with return code {result.returncode}")
            logger.error(f"Error Message: {result.stderr} | {result.stdout}")
    except Exception as e:
        logger.error(f"Error checking service state for {service_name}: {e}")
        return None


def map_service_status(status):
    """Map service status to model choices."""
    service_status_map = {
        'RUNNING': ServicesStatus.STATUS_CHOICES.running,
        'STOPPED': ServicesStatus.STATUS_CHOICES.stopped,
        'FATAL': ServicesStatus.STATUS_CHOICES.fatal,
        'UNKNOWN': ServicesStatus.STATUS_CHOICES.unknown,
        'STARTING': ServicesStatus.STATUS_CHOICES.starting,
        'STOPPING': ServicesStatus.STATUS_CHOICES.stopping,
        'BACKOFF': ServicesStatus.STATUS_CHOICES.backoff,
        'EXITED': ServicesStatus.STATUS_CHOICES.exited,
        'UNINIT': ServicesStatus.STATUS_CHOICES.uninit,
        'None': ServicesStatus.STATUS_CHOICES.unknown
    }
    return service_status_map.get(status, ServicesStatus.STATUS_CHOICES.unknown)


@shared_task(max_retries=0)
def execute_script(service_id, service_request_type=None, file_process_sh=None, service_status_log_id=None):
    """
    Execute a bash script for service management (Celery version).

    Parameters
    ----------
    service_id : int
        The ID of the service to manage
    service_request_type : str
        The type of request (e.g., 'stop', 'start')
    file_process_sh : str
        Path to the bash script to execute
    service_status_log_id : int
        The ID of the service status log entry

    Returns
    -------
    None
    """
    service = ServicesStatus.objects.get(id=service_id)
    service_status_log = ServiceStatusLog.objects.get(id=service_status_log_id)
    try:
        service_status_log.previous_status = map_service_status(
            check_service_state(service.server_service_name)
        )

        result = subprocess.run(
            ['bash', file_process_sh],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=300,
            check=True
        )

        if result.returncode == 0:
            service_status_log.new_status = map_service_status(
                check_service_state(service.server_service_name)
            )
            service_status_log.message = f"{service.name} service {service_request_type} successfully run."
        else:
            service_status_log.new_status = map_service_status(
                check_service_state(service.server_service_name)
            )
            service_status_log.message = f"Error {service_request_type}ing {service.name}"
            service_status_log.exception = result.stderr.decode('utf-8')

    except subprocess.TimeoutExpired:
        service_status_log.new_status = map_service_status(
            check_service_state(service.server_service_name)
        )
        service_status_log.message = f"Timeout {service_request_type}ing {service.name}"
        service_status_log.exception = "Script execution timed out after 300 seconds"
    except subprocess.CalledProcessError as e:
        service_status_log.message = f"Error {service_request_type}ing {service.name}"
        service_status_log.exception = str(e.stderr)
        logger.error(f"Command failed with return code {e.returncode}")
        logger.error(f"Error Message: {e.stderr} | {e.stdout}")
    except Exception as e:
        service_status_log.message = f"Error {service_request_type}ing {service.name}"
        service_status_log.exception = str(e)
        logger.error(f"Error executing script: {e}", exc_info=True)
    finally:
        service_status_log.save()


@shared_task(max_retries=0, time_limit=30_000)
def scheduled_holiday_service_stop():
    """
    Scheduled task to identify public holidays and stop services at the correct time.
    """
    now = timezone.localtime()
    today = now.date()
    holiday = PublicHoliday.objects.filter(date=today).first()

    if not holiday:
        logger.info("Today is not a public holiday")
        try:
            task = PeriodicTask.objects.get(name='check_and_stop_for_holiday')
            task.enabled = False
            task.save()
            logger.info("Disabled periodic task 'check_and_stop_for_holiday' - holiday was removed.")
        except PeriodicTask.DoesNotExist:
            logger.info("Periodic task 'check_and_stop_for_holiday' not found.")
        return

    if holiday.close_time:
        market_close_offset = int(django_settings.HALF_DAY_PUBLIC_HOLIDAYS_OFFSET)
        close_dt = timezone.make_aware(
            datetime.datetime.combine(today, holiday.close_time)
        ).replace(second=0, microsecond=0) + datetime.timedelta(minutes=market_close_offset)
        close_time = holiday.close_time
    else:
        close_time = datetime.time(8, 55)
        close_dt = timezone.make_aware(
            datetime.datetime.combine(today, close_time)
        ).replace(second=0, microsecond=0)

    if now >= close_dt:
        logger.info(f"Holiday closing time met: {close_time}. Sending stop signal.")
        try:
            stop_market_services.delay()
        except Exception as e:
            logger.error(f"Error triggering stop_market_services: {e}", exc_info=True)


@shared_task(max_retries=0, time_limit=30_000)
def stop_market_services():
    """
    Stops market_data and order_management services if required.
    """
    NON_RUNNING_STATUSES = {'STOPPED', 'STOPPING', 'EXITED', 'FATAL', 'UNINIT'}

    services = [
        ('market_data', 'stop_market_data_.sh'),
        ('order_management', 'stop_order_management_.sh'),
    ]
    system_user = get_system_user()

    for service_name, script_name in services:
        try:
            service_obj = ServicesStatus.objects.get(server_service_name=service_name)

            current_status = check_service_state(service_name)
            if current_status and current_status.upper() in NON_RUNNING_STATUSES:
                logger.info(
                    f"{service_name} service is not running (status: {current_status}). Skipping stop command."
                )
                continue

            log_obj = ServiceStatusLog.objects.create(
                service=service_obj,
                modified_by=system_user
            )
            file_process_sh = os.path.join(django_settings.ROOT_DIR, 'utility', script_name)
            execute_script.delay(
                service_id=service_obj.id,
                service_request_type='stop',
                file_process_sh=file_process_sh,
                service_status_log_id=log_obj.id
            )
            logger.info(f"Stopping {service_name} service (current status: {current_status})...")
        except Exception as e:
            logger.error(f"Error stopping {service_name} service: {e}", exc_info=True)


@shared_task(max_retries=0)
def daily_holiday_scheduler():
    """
    Daily scheduler task that checks if today is a public holiday and dynamically
    schedules the minute-by-minute holiday service stop check.

    This mimics the APScheduler behavior where a job is only scheduled on holidays.
    """
    now = timezone.localtime()
    today = now.date()
    holiday = PublicHoliday.objects.filter(date=today).first()

    task_name = 'check_and_stop_for_holiday'

    if holiday:
        logger.info(f"Today is a public holiday: {holiday}. Scheduling minute-by-minute checks.")

        expiration_time = timezone.make_aware(
            datetime.datetime.combine(today, datetime.time(16, 0))
        )

        schedule, schedule_created = CrontabSchedule.objects.get_or_create(
            minute='*',
            hour='8-16',
            day_of_week='*',
            day_of_month=str(today.day),
            month_of_year=str(today.month),
            timezone=timezone.get_current_timezone(),
        )

        periodic_task, task_created = PeriodicTask.objects.get_or_create(
            name=task_name,
            defaults={
                'crontab': schedule,
                'task': 'sharekiosk_backend.core.celery_tasks.scheduled_holiday_service_stop',
                'enabled': True,
                'expires': expiration_time,
            }
        )

        if not task_created:
            periodic_task.crontab = schedule
            periodic_task.enabled = True
            periodic_task.expires = expiration_time
            periodic_task.save()
    else:
        try:
            task = PeriodicTask.objects.get(name=task_name)
            task.enabled = False
            task.save()
            logger.info(f"Disabled periodic task '{task_name}' - not a holiday today.")
        except PeriodicTask.DoesNotExist:
            logger.info(f"No periodic task '{task_name}' found - nothing to disable.")
