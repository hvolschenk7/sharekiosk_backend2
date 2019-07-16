from django.apps import AppConfig


class UsersAppConfig(AppConfig):

    name = "sharekiosk_backend.users"
    verbose_name = "Users"

    def ready(self):
        try:
            import sharekiosk_backend.users.signals  # noqa F401
        except ImportError:
            pass
