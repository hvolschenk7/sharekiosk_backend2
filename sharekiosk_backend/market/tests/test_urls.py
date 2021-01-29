from django.urls import reverse, resolve
from faker import Faker


def test_security_list_view_v2():
    assert reverse("market:security_list_view_v2") == "/market/api/v2/securities/"
    assert (
        resolve("/market/api/v2/securities/").view_name
        == "market:security_list_view_v2"
    )


def test_market_data_list_view_v2():
    faker = Faker()
    security_id = faker.pystr(min_chars=15, max_chars=50)

    assert (
        reverse("market:market_data_list_view_v2", kwargs={"security_id": security_id})
        == f"/market/api/v2/market_data/{security_id}/"
    )
    assert (
        resolve(f"/market/api/v2/market_data/{security_id}/").view_name
        == "market:market_data_list_view_v2"
    )


def test_security_overview_view_v2():
    faker = Faker()
    security_id = faker.pystr(min_chars=15, max_chars=50)

    assert (
        reverse("market:security_overview_view_v2", kwargs={"security_id": security_id})
        == f"/market/api/v2/overview/{security_id}/"
    )
    assert (
        resolve(f"/market/api/v2/overview/{security_id}/").view_name
        == "market:security_overview_view_v2"
    )


def test_mds_connection_status_api_v2():
    assert (
        reverse("market:mds_connection_status_api_v2")
        == "/market/api/v2/mds_connection_status/"
    )
    assert (
        resolve("/market/api/v2/mds_connection_status/").view_name
        == "market:mds_connection_status_api_v2"
    )


def test_oms_connection_status_api_v2():
    assert (
        reverse("market:oms_connection_status_api_v2")
        == "/market/api/v2/oms_connection_status/"
    )
    assert (
        resolve("/market/api/v2/oms_connection_status/").view_name
        == "market:oms_connection_status_api_v2"
    )


def test_market_status_api_v2():
    assert reverse("market:market_status_api_v2") == "/market/api/v2/status/"
    assert resolve("/market/api/v2/status/").view_name == "market:market_status_api_v2"


def test_security_autocomplete_view():
    assert reverse("market:autocomplete") == "/market/autocomplete/"
    assert resolve("/market/autocomplete/").view_name == "market:autocomplete"
