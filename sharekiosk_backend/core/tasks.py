import logging
import dramatiq
import subprocess
import datetime
import os

from allauth.account.adapter import get_adapter
from django.conf import settings as django_settings
from django.utils import timezone

from .models import ServicesStatus, ServiceStatusLog
from sharekiosk_backend.auth.utils import get_system_user
from sharekiosk_backend.market.models import PublicHoliday

logger = logging.getLogger(__name__)

@dramatiq.actor(max_retries=0, time_limit=30_000)
def scheduled_holiday_service_stop():
    """
    Scheduled task to identify public holidays and stop services at the correct time.
    """
    now = timezone.localtime()
    today = now.date()
    holiday = PublicHoliday.objects.filter(date=today).first()
    if not holiday:
        return

    if holiday.close_time:
        close_dt = timezone.make_aware(
            datetime.datetime.combine(today, holiday.close_time)
        ).replace(second=0, microsecond=0)
        if now >= close_dt:
            logger.info(f"Holiday closing time met: {holiday.close_time}. Sending stop signal.")
            stop_market_services.send()
    else:
        default_stop_time = datetime.time(8, 55)
        default_stop_dt = timezone.make_aware(
            datetime.datetime.combine(today, default_stop_time)
        ).replace(second=0, microsecond=0)
        if now >= default_stop_dt:
            logger.info(f"Holiday closing time met: {default_stop_time}. Sending stop signal.")
            stop_market_services.send()

@dramatiq.actor(max_retries=0, time_limit=30_000)
def stop_market_services():
    """
    Stops market_data and order_management services if required.
    """
    NON_RUNNING_STATUSES = {'STOPPED', 'STOPPING', 'EXITED', 'FATAL', 'UNINIT'}
    
    services = [
        ('market_data', 'stop_market_data.sh'),
        ('order_management', 'stop_order_management.sh'),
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
            execute_script.send_with_options(
                args=(service_obj.id,), kwargs={
                    'service_request_type': 'stop',
                    'file_process_sh': file_process_sh,
                    'service_status_log': log_obj.id
                }
            )
            logger.info(f"Stopping {service_name} service (current status: {current_status})...")
        except Exception as e:
            logger.error(f"Error stopping {service_name} service: {e}")

@dramatiq.actor
def delete_old_job_executions(max_age=604_800):
    """This task deletes all apscheduler job executions older than `max_age` from the database."""
    from django_apscheduler.models import DjangoJobExecution

    DjangoJobExecution.objects.delete_old_job_executions(max_age)


@dramatiq.actor(max_retries=0)
def _send_service_status_change_notification_email(service):
    """
    This is a function to send an email notification if a service is in a fatal state.
    Parameters
    ----------
    service

    Returns
    -------
    None
    """
    from django.contrib.auth import get_user_model
    from django.db import connection
    from sharekiosk_backend.brokers.models import Broker

    superusers = get_user_model().objects.filter(is_active=True, is_superuser=True)
    # Email notifying superusers that the service has entered a different state mostly fatal state

    email_template = "core/email/service_status_change_notification"

    ctx = {"service": service}

    broker = Broker.objects.get(schema_name=connection.tenant.schema_name)
    connection.tenant = broker

    for superuser in superusers:
        user_name = superuser.username
        ctx["broker"] = connection.tenant
        ctx["user_name"] = user_name

        get_adapter().send_mail(email_template, superuser.email, ctx)


def check_service_state(service_name):
    """This task checks for the service name status.
    :param service_name: service name to check
    :return: service name status
    """
    try:
        # Check the status of the service via subprocess command
        result = subprocess.run(['supervisorctl', 'status', service_name], capture_output=True, text=True)
        output = result.stdout.strip().split('\n')
        if len(output) > 0:
            status_section = output[0].split()
            if len(status_section) >= 2:
                return status_section[1]
    except Exception as e:
        logger.info(f"Error occurred while getting service state: {e}")
        return None


def log_new_status(service_status, status):
    """
    Logs an error for a new service status and raises an exception.
    """
    logger.error(f"New service status {status} for {service_status.name}")
    raise Exception(f"New service status {status} for {service_status.name}")


def map_service_status(status):
    """
    Maps service statuses to their corresponding status choices stored in the Service Status model.
    Parameters
    ----------
    status

    Returns
    -------
    Mapped service status in the Service Status model.
    """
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
    return service_status_map[status]


def update_service_status(service_status):
    """
    Updates the status of a single service in the database.
    """
    status = check_service_state(service_status.server_service_name)
    before_update_status = service_status.status
    if status and status.lower() in ServicesStatus.STATUS_CHOICES:
        service_status.status = map_service_status(status)
        service_status.save(update_fields=["status", "modified"])
        # Send email only when service status is in fatal status and only if status has changed to avoid email resends
        if service_status.status == ServicesStatus.STATUS_CHOICES.fatal \
            and before_update_status != ServicesStatus.STATUS_CHOICES.fatal:
            _send_service_status_change_notification_email(service_status)
    else:
        log_new_status(service_status, status)


@dramatiq.actor(max_retries=0)
def get_services_status():
    """
    This task gets the services status and updates the database with the services status.
    """
    services_statuses = ServicesStatus.objects.all()
    for service_status in services_statuses:
        update_service_status(service_status)


@dramatiq.actor(max_retries=0)
def execute_script(service, service_request_type=None, file_process_sh=None, service_status_log=None):
    """
    Executes the invoked script. This function takes the service and the associated bash script and executes the
    bash script. It then updates the status log of the service to the returned status.
    Parameters
    ----------
    service
    service_request_type
    file_process_sh
    service_status_log

    Returns
    -------
    None
    """
    service = ServicesStatus.objects.get(id=service)
    service_status_log = ServiceStatusLog.objects.get(id=service_status_log)
    service_status_log.previous_status = map_service_status(check_service_state(service.server_service_name))
    try:
        result = subprocess.run(['bash', file_process_sh], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        if result.returncode == 0:
            service_status_log.new_status = map_service_status(check_service_state(service.server_service_name))
            service_status_log.message = f"{service.name} service {service_request_type} successfully run."
        else:
            service_status_log.new_status = map_service_status(check_service_state(service.server_service_name))
            service_status_log.message = f"Error {service_request_type}ing {service.name}"
            service_status_log.exception = str(result.stderr)
    except Exception as e:
        service_status_log.new_status = check_service_state(service.server_service_name)
        service_status_log.message = f"Error {service_request_type}ing {service.name}"
        service_status_log.exception = str(e)
    service_status_log.save()
