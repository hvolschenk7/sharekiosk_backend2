from django.urls import reverse, resolve

from ...clients.tests.factories import IndividualClientFactory


def test_holdings_api_v1():
    test_client = IndividualClientFactory.create()
    assert (
        reverse(
            "registry:holdings_api_v1", kwargs={"account_id": test_client.account_id}
        )
        == f"/registry/api/v1/holdings/{test_client.account_id}/"
    )
    assert (
        resolve(f"/registry/api/v1/holdings/{test_client.account_id}/").view_name
        == "registry:holdings_api_v1"
    )


def test_holdings_api_v2():
    test_client = IndividualClientFactory.create()
    assert (
        reverse(
            "registry:holdings_api_v2", kwargs={"account_id": test_client.account_id}
        )
        == f"/registry/api/v2/holdings/{test_client.account_id}/"
    )
    assert (
        resolve(f"/registry/api/v2/holdings/{test_client.account_id}/").view_name
        == "registry:holdings_api_v2"
    )


def test_holdings_detail_api_v1():
    assert (
        reverse("registry:holdings_detail_api_v1")
        == f"/registry/api/v1/holdings_detail/"
    )
    assert (
        resolve(f"/registry/api/v1/holdings_detail/").view_name
        == "registry:holdings_detail_api_v1"
    )


def test_transactions_api_v1():
    test_client = IndividualClientFactory.create()
    assert (
        reverse(
            "registry:transactions_api_v1",
            kwargs={"account_id": test_client.account_id},
        )
        == f"/registry/api/v1/transactions/{test_client.account_id}/"
    )
    assert (
        resolve(f"/registry/api/v1/transactions/{test_client.account_id}/").view_name
        == "registry:transactions_api_v1"
    )


def test_connection_status_api_v1():
    assert (
        reverse("registry:connection_status_api_v1")
        == f"/registry/api/v1/connection_status/"
    )
    assert (
        resolve(f"/registry/api/v1/connection_status/").view_name
        == "registry:connection_status_api_v1"
    )


def test_holdings():
    assert reverse("registry:holdings") == f"/registry/holdings/"
    assert resolve(f"/registry/holdings/").view_name == "registry:holdings"


def test_transactions():
    assert reverse("registry:transactions") == f"/registry/transactions/"
    assert resolve(f"/registry/transactions/").view_name == "registry:transactions"


def test_holdings_table():
    assert reverse("registry:holdings_html_table") == f"/registry/html/holdings/table/"
    assert (
        resolve(f"/registry/html/holdings/table/").view_name
        == "registry:holdings_html_table"
    )


def test_transactions_table():
    assert (
        reverse("registry:transactions_html_table")
        == f"/registry/html/transactions/table/"
    )
    assert (
        resolve(f"/registry/html/transactions/table/").view_name
        == "registry:transactions_html_table"
    )
