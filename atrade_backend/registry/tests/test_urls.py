from django.urls import reverse, resolve

from ...clients.tests.factories import IndividualClientFactory


def test_holdings():
    test_client = IndividualClientFactory.create()
    assert (
        reverse("registry:holdings", kwargs={"uuid": test_client.uuid})
        == f"/registry/api/v1/holdings/{test_client.uuid}/"
    )
    assert (
        resolve(f"/registry/api/v1/holdings/{test_client.uuid}/").view_name
        == "registry:holdings"
    )


def test_transactions():
    test_client = IndividualClientFactory.create()
    assert (
        reverse("registry:transactions", kwargs={"uuid": test_client.uuid})
        == f"/registry/api/v1/transactions/{test_client.uuid}/"
    )
    assert (
        resolve(f"/registry/api/v1/transactions/{test_client.uuid}/").view_name
        == "registry:transactions"
    )


def test_connection_status():
    assert (
        reverse("registry:connection_status")
        == f"/registry/api/v1/connection_status/"
    )
    assert (
        resolve(f"/registry/api/v1/connection_status/").view_name
        == "registry:connection_status"
    )
