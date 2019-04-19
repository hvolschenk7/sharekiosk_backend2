from django.apps import AppConfig


class WorkflowCommentsAppConfig(AppConfig):

    name = "atrade_backend.comments"
    verbose_name = "comments"

    def ready(self):
        # Import signals module so that receiver decorator can be registered.
        import atrade_backend.comments.signals  # noqa
