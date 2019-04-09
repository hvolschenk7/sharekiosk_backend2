import dramatiq


@dramatiq.actor
def delete_old_job_executions(max_age=604_800):
    """This task deletes all apscheduler job executions older than `max_age` from the database.
    """
    from django_apscheduler.models import DjangoJobExecution

    DjangoJobExecution.objects.delete_old_job_executions(max_age)
