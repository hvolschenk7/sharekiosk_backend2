import os
from celery import Celery

from dotenv import load_dotenv
from pathlib import Path

ROOT_DIR = Path(__file__).parents[
    1
]  # (sharekiosk_backend/config/settings/base.py - 2 = sharekiosk_backend/)

env_path = Path(ROOT_DIR) / ".env"
load_dotenv(dotenv_path=env_path)

# Set the default Django settings module for the 'celery' program.
environment_setting = os.getenv('DJANGO_SETTINGS_MODULE', 'config.settings.local')

os.environ.setdefault('DJANGO_SETTINGS_MODULE', environment_setting)

# Create Celery application instance
app = Celery('sharekiosk_backend')

# Configure Celery using the Django settings
# The 'CELERY' namespace means all Celery settings must start with 'CELERY_'
app.config_from_object('django.conf:settings', namespace='CELERY')

# Auto-discover celery tasks
app.autodiscover_tasks(['sharekiosk_backend.core'], related_name='celery_tasks')


# Optional debug task
@app.task(bind=True, ignore_result=True)
def debug_task(self):
    """Debug task to verify Celery is working"""
    print(f'Request: {self.request!r}')
