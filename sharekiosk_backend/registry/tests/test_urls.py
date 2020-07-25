from django.urls import reverse, resolve

from ...clients.tests.factories import IndividualClientFactory


def test_accounts_api_v2():
    test_client = IndividualClientFactory.create()
    assert (
        reverse(
            "registry:accounts_api_v2", kwargs={"account_id": test_client.account_id}
        )
        == f"/registry/api/v2/accounts/{test_client.account_id}/"
    )
    assert (
        resolve(f"/registry/api/v2/accounts/{test_client.account_id}/").view_name
        == "registry:accounts_api_v2"
    )


def test_account_detail_api_v2():
    assert (
        reverse("registry:account_detail_api_v2") == f"/registry/api/v2/account_detail/"
    )
    assert (
        resolve(f"/registry/api/v2/account_detail/").view_name
        == "registry:account_detail_api_v2"
    )


def test_transactions_api_v2():
    test_client = IndividualClientFactory.create()
    assert (
        reverse(
            "registry:transactions_api_v2",
            kwargs={"account_id": test_client.account_id},
        )
        == f"/registry/api/v2/transactions/{test_client.account_id}/"
    )
    assert (
        resolve(f"/registry/api/v2/transactions/{test_client.account_id}/").view_name
        == "registry:transactions_api_v2"
    )


def test_connection_status_api_v2():
    assert (
        reverse("registry:connection_status_api_v2")
        == f"/registry/api/v2/connection_status/"
    )
    assert (
        resolve(f"/registry/api/v2/connection_status/").view_name
        == "registry:connection_status_api_v2"
    )


def test_accounts():
    assert reverse("registry:accounts") == f"/registry/accounts/"
    assert resolve(f"/registry/accounts/").view_name == "registry:accounts"


def test_positions():
    assert reverse("registry:positions") == f"/registry/positions/"
    assert resolve(f"/registry/positions/").view_name == "registry:positions"


def test_transactions():
    assert reverse("registry:transactions") == f"/registry/transactions/"
    assert resolve(f"/registry/transactions/").view_name == "registry:transactions"


def test_account_table():
    assert reverse("registry:account_html_table") == f"/registry/html/accounts/table/"
    assert (
        resolve(f"/registry/html/accounts/table/").view_name
        == "registry:account_html_table"
    )


def test_position_table():
    assert reverse("registry:position_html_table") == f"/registry/html/positions/table/"
    assert (
        resolve(f"/registry/html/positions/table/").view_name
        == "registry:position_html_table"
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
