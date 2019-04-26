import atexit
import logging

from flask import Flask

from unsync import (
    unsync,
)  # Import unsync to set event loop and start ambient unsync thread

from wtfix.apps.api.rest import RESTfulServiceApp
from wtfix.conf import settings
from wtfix.pipeline import BasePipeline

app = Flask(__name__)


def get_wsgi_application(environ, start_response, session_name=None):
    gunicorn_logger = logging.getLogger("gunicorn.error")
    app.logger.handlers = gunicorn_logger.handlers
    app.logger.setLevel(gunicorn_logger.level)

    settings.logger = app.logger

    if session_name is None:
        session_name = settings.default_session_name

    app.fix_pipeline = BasePipeline(session_name=session_name)

    if RESTfulServiceApp.name not in app.fix_pipeline.apps.keys():
        app.logger.warning(
            f"'{RESTfulServiceApp.name}' was not found in the pipeline. It might be unnecessary to run "
            f"WTFIX with a Flask server (unless any of your custom apps also need to serve HTTP requests). "
            f"You should probably use 'run_client.py' instead if you want to use WTFIX as a standalone application."
        )

    atexit.register(
        app.fix_pipeline.stop().result
    )  # Stop the pipeline when the server is shut down
    app.fix_pipeline.start().result()

    return app
