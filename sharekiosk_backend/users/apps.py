from django.apps import AppConfig


class UsersAppConfig(AppConfig):

    name = "sharekiosk_backend.users"
    verbose_name = "Users"

    def ready(self):
        from allauth.account.models import EmailAddress
        from simple_history import register
        try:
            register(EmailAddress, app=__package__)  # Ensure email address history is tracked by Django Simple History
        except:
            pass
        try:
            import sharekiosk_backend.users.signals  # noqa F401
        except ImportError:
            pass


