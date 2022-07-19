import json
from unittest import mock

import pytest

from sharekiosk_backend.clients.tests.factories import IndividualClientFactory, IndividualFactory
from sharekiosk_backend.encumbrances.models import Encumbrance

from ...registry import tasks


@pytest.mark.django_db
def test_get_encumbrances_by_account_id(encumbrances_response_success):

    sample = json.loads(encumbrances_response_success.content.decode("UTF-8"))

    for entry in sample["data"][:1]:
        account = entry["items"][0]["account"]
        individual = IndividualFactory.create(identifier=8507025058088, fica_compliant=True)
        client = IndividualClientFactory.create(client_id=account,
                                                registry_sync_active=True,
                                                juristic_person_individual=individual)

    encumbrances_response_success.content = json.dumps(sample).encode("UTF-8")

    with mock.patch(
        "sharekiosk_backend.registry.api.transports.RegistryHTTPTransport.get_token",
        return_value="some_token",
    ):
        with mock.patch(
            "requests.sessions.Session.request", return_value=encumbrances_response_success
        ):

            assert Encumbrance.objects.count() == 0
            assert (
                tasks.get_encumbrances(account_ids=[sample["data"][0]["items"][0]["account"]]) == 1
            )

            assert Encumbrance.objects.count() == 1

    Encumbrance.objects.all().delete()


@pytest.mark.django_db
def test_get_encumbrances_none_found(encumbrances_response_success):

    with mock.patch(
        "sharekiosk_backend.registry.api.transports.RegistryHTTPTransport.get_token",
        return_value="some_token",
    ):
        with mock.patch(
            "requests.sessions.Session.request", return_value=encumbrances_response_success
        ):
            assert tasks.get_encumbrances(account_ids=['123']) == 0
            assert Encumbrance.objects.count() == 0
