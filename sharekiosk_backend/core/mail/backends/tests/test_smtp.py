from unittest import mock

import pytest
from django.core.exceptions import ImproperlyConfigured
from django.core.mail import get_connection

from sharekiosk_backend.users.tests.factories import UserFactory


def test_unknown_config_setting_raises_exception(settings):
    settings.EMAIL_BACKEND = (
        "sharekiosk_backend.core.mail.backends.smtp.RecipientFilterEmailBackend"
    )
    settings.EMAIL_ALLOWLIST = None

    with pytest.raises(
        ImproperlyConfigured,
        match="Unknown value 'None' configured for EMAIL_ALLOWLIST.",
    ):
        get_connection()


@pytest.mark.django_db(transaction=True)
def test_get_allowlist(settings):
    settings.EMAIL_BACKEND = (
        "sharekiosk_backend.core.mail.backends.smtp.RecipientFilterEmailBackend"
    )

    user_addrs = []
    # Create some users
    for _ in range(3):
        user = UserFactory.create(is_staff=True)
        user_addrs.append(user.email)
        UserFactory.create(is_staff=False)  # Non-staff users

    backend = get_connection()
    allowlist = backend._get_allowlist()
    assert len(allowlist) == len(user_addrs)
    assert all(user_addr in allowlist for user_addr in user_addrs)


@pytest.mark.django_db(transaction=True)
def test_staff_filter_enabled_excludes_non_staff_email_addresses(settings, email_msg):
    settings.EMAIL_BACKEND = (
        "sharekiosk_backend.core.mail.backends.smtp.RecipientFilterEmailBackend"
    )

    user_addrs = []
    # Create some staff users
    for _ in range(3):
        user = UserFactory.create(is_staff=True)
        user_addrs.append(user.email)

    email_msg.to = email_msg.to + user_addrs

    backend = get_connection()
    connection_mock = mock.MagicMock(backend.connection_class)
    backend.connection = connection_mock

    assert backend._send(email_msg)
    assert connection_mock.sendmail.call_count == 1

    recipients_addrs = connection_mock.sendmail.call_args.args[1]
    assert len(recipients_addrs) == len(user_addrs)

    assert all(user_addr in recipients_addrs for user_addr in user_addrs)


@pytest.mark.django_db(transaction=True)
def test_staff_filter_disabled_includes_all_email_addresses(settings, email_msg):
    settings.EMAIL_BACKEND = (
        "sharekiosk_backend.core.mail.backends.smtp.RecipientFilterEmailBackend"
    )
    settings.EMAIL_ALLOWLIST = "all"

    user_addrs = []
    # Create some staff users
    for _ in range(3):
        user = UserFactory.create(is_staff=True)
        user_addrs.append(user.email)

    backend = get_connection()
    connection_mock = mock.MagicMock(backend.connection_class)
    backend.connection = connection_mock

    assert backend._send(email_msg)
    assert connection_mock.sendmail.call_count == 1

    recipients_addrs = connection_mock.sendmail.call_args.args[1]
    assert len(recipients_addrs) == 1
    assert email_msg.to[0] in recipients_addrs
