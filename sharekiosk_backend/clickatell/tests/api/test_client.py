from unittest import mock

import pytest
from django.core.exceptions import ImproperlyConfigured

from sharekiosk_backend.clickatell.api.client import ClickatellClient
from sharekiosk_backend.clickatell.api.transports import ClickatellHTTPTransport
from sharekiosk_backend.clients.tests.factories import (
    IndividualClientFactory,
    CompanyClientFactory,
    TrustClientFactory,
)


def test_unknown_config_setting_raises_exception(settings):
    settings.CLICKATELL_ALLOWLIST = None

    with pytest.raises(
        ImproperlyConfigured,
        match="Unknown value 'None' configured for CLICKATELL_ALLOWLIST.",
    ):
        ClickatellClient()


@pytest.mark.django_db(transaction=True)
def test_get_allowlist_only_includes_staff_phone_numbers(settings):
    staff_contacts = []

    for _ in range(2):
        for client_factory in [
            IndividualClientFactory,
            CompanyClientFactory,
            TrustClientFactory,
        ]:
            staff_client = client_factory.create(user__is_staff=True)
            staff_contacts.append(staff_client.juristic_person.contact)

            client_factory.create(user__is_staff=False)  # Non-staff client

    client = ClickatellClient()
    allowlist = client._get_allowlist()
    assert len(allowlist) == len(staff_contacts)
    assert all(str(contact.cell_phone) in allowlist for contact in staff_contacts)


@pytest.mark.django_db(transaction=True)
def test_staff_filter_enabled_excludes_non_staff_phone_numbers(settings):
    staff_contacts = []

    for _ in range(2):
        for client_factory in [
            IndividualClientFactory,
            CompanyClientFactory,
            TrustClientFactory,
        ]:
            staff_client = client_factory.create(user__is_staff=True)
            staff_contacts.append(staff_client.juristic_person.contact)

            client_factory.create(user__is_staff=False)  # Non-staff client

    staff_phone_no = str(staff_contacts[0].cell_phone)
    content = {
        "content": "This is a test message!",
        "to": [staff_phone_no, "+00000000000"],
    }

    client = ClickatellClient()
    transport_mock = mock.MagicMock(ClickatellHTTPTransport)
    client.transport = transport_mock

    client.request("POST", "messages", content)

    assert transport_mock.send.call_count == 1
    recipient_phone_nos = transport_mock.send.call_args.kwargs["content"]["to"]
    assert len(recipient_phone_nos) == 1
    assert recipient_phone_nos[0] == staff_phone_no


@pytest.mark.django_db(transaction=True)
def test_staff_filter_disabled_includes_all_phone_numbers(settings):
    settings.CLICKATELL_ALLOWLIST = "all"

    staff_contacts = []

    for _ in range(2):
        for client_factory in [
            IndividualClientFactory,
            CompanyClientFactory,
            TrustClientFactory,
        ]:
            staff_client = client_factory.create(user__is_staff=True)
            staff_contacts.append(staff_client.juristic_person.contact)

            client_factory.create(user__is_staff=False)  # Non-staff client

    staff_phone_no = str(staff_contacts[0].cell_phone)
    recipients = [staff_phone_no, "+00000000000"]
    content = {
        "content": "This is a test message!",
        "to": recipients,
    }

    client = ClickatellClient()
    transport_mock = mock.MagicMock(ClickatellHTTPTransport)
    client.transport = transport_mock

    client.request("POST", "messages", content)

    assert transport_mock.send.call_count == 1
    recipient_phone_nos = transport_mock.send.call_args.kwargs["content"]["to"]
    assert len(recipient_phone_nos) == len(recipients)
    assert all(phone_no in recipient_phone_nos for phone_no in recipients)
