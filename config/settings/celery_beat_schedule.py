"""
Celery Beat Periodic Task Schedule Configuration
https://docs.celeryq.dev/en/stable/userguide/periodic-tasks.html
"""
from celery.schedules import crontab

CELERY_BEAT_SCHEDULE = {
    'daily_holiday_scheduler': {
        'task': 'sharekiosk_backend.core.celery_tasks.daily_holiday_scheduler',
        'schedule': crontab(hour=8, minute=45, day_of_week='mon-fri'),  # Run at 8:45 AM on weekdays
    },   
}
