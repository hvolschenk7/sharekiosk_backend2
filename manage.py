#!/usr/bin/env python
import os
import sys
from dotenv import load_dotenv
from pathlib import Path  # python3 only

# Import unsync to set event loop and start ambient unsync thread
from unsync import unsync  # noqa

ROOT_DIR = Path(__file__).parents[
    0
]  # (sharekiosk_backend/manage.py - 1 = sharekiosk_backend/)

env_path = Path(ROOT_DIR) / ".env"
load_dotenv(dotenv_path=env_path)

if __name__ == "__main__":
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.local")

    try:
        from django.core.management import execute_from_command_line
    except ImportError:
        # The above import may fail for some other reason. Ensure that the
        # issue is really that Django is missing to avoid masking other
        # exceptions on Python 2.
        try:
            import django  # noqa
        except ImportError:
            raise ImportError(
                "Couldn't import Django. Are you sure it's installed and "
                "available on your PYTHONPATH environment variable? Did you "
                "forget to activate a virtual environment?"
            )

        raise

    # This allows easy placement of apps within the interior
    # sharekiosk_backend directory.
    current_path = os.path.dirname(os.path.abspath(__file__))
    sys.path.append(os.path.join(current_path, "sharekiosk_backend"))

    execute_from_command_line(sys.argv)
