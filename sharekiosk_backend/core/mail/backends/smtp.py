import smtplib

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.exceptions import ImproperlyConfigured
from django.core.mail.backends.smtp import EmailBackend
from django.core.mail.message import sanitize_address


class WhitelistEmailBackend(EmailBackend):
    """
    A Django email backend that filters outbound email based on the recipient's address.

    This can be used to filter emails that will be send from pre-production systems, for example.
    """

    def __init__(
        self,
        host=None,
        port=None,
        username=None,
        password=None,
        use_tls=None,
        fail_silently=False,
        use_ssl=None,
        timeout=None,
        ssl_keyfile=None,
        ssl_certfile=None,
        **kwargs,
    ):
        super().__init__(
            host=host,
            port=port,
            username=username,
            password=password,
            use_tls=use_tls,
            fail_silently=fail_silently,
            use_ssl=use_ssl,
            timeout=timeout,
            ssl_keyfile=ssl_keyfile,
            ssl_certfile=ssl_certfile,
            **kwargs,
        )

        config_setting = settings.EMAIL_WHITELIST
        if config_setting == "staff":
            self._whitelist_enabled = True
        elif config_setting == "all":
            self._whitelist_enabled = False
        else:
            raise ImproperlyConfigured(
                f"Unknown value '{config_setting}' configured for EMAIL_WHITELIST."
            )

        if self._whitelist_enabled:
            user_model = get_user_model()
            email_field_name = user_model.get_email_field_name()

            self._whitelist = set(
                get_user_model()
                .objects.values_list(email_field_name, flat=True)
                .filter(is_staff=True)
            )
        else:
            self._whitelist = set()

    def _send(self, email_message):
        if not email_message.recipients():
            return False

        encoding = email_message.encoding or settings.DEFAULT_CHARSET
        recipients = {
            sanitize_address(addr, encoding) for addr in email_message.recipients()
        }

        if self._whitelist_enabled:
            encoded_whitelist = {
                sanitize_address(addr, encoding) for addr in self._whitelist
            }
            recipients = recipients & encoded_whitelist

        if not recipients:
            return False

        from_email = sanitize_address(email_message.from_email, encoding)
        message = email_message.message()

        try:
            self.connection.sendmail(
                from_email, recipients, message.as_bytes(linesep="\r\n")
            )
        except smtplib.SMTPException:
            if not self.fail_silently:
                raise
            return False
        return True
