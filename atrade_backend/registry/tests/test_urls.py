from django.urls import reverse, resolve

from ...clients.tests.factories import IndividualClientFactory


def test_holdings():
    test_client = IndividualClientFactory.create()
    assert (
        reverse("registry:holdings", kwargs={"uuid": test_client.uuid})
        == f"/registry/holdings/{test_client.uuid}/"
    )
    assert (
        resolve(f"/registry/holdings/{test_client.uuid}/").view_name
        == "registry:holdings"
    )
