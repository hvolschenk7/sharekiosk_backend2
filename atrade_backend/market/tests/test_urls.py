from django.urls import reverse, resolve
from faker import Faker


def test_security_list_view_v1():
    assert reverse("market:security_list_view_v1") == f"/market/api/v1/securities/"
    assert (
        resolve(f"/market/api/v1/securities/").view_name
        == "market:security_list_view_v1"
    )


def test_market_data_list_view_v1():
    faker = Faker()
    security_id = faker.pystr(min_chars=15, max_chars=50)

    assert (
        reverse("market:market_data_list_view_v1", kwargs={"security_id": security_id})
        == f"/market/api/v1/market_data/{security_id}/"
    )
    assert (
        resolve(f"/market/api/v1/market_data/{security_id}/").view_name
        == "market:market_data_list_view_v1"
    )


def test_security_overview_view_v1():
    faker = Faker()
    security_id = faker.pystr(min_chars=15, max_chars=50)

    assert (
        reverse("market:security_overview_view_v1", kwargs={"security_id": security_id})
        == f"/market/api/v1/overview/{security_id}/"
    )
    assert (
        resolve(f"/market/api/v1/overview/{security_id}/").view_name
        == "market:security_overview_view_v1"
    )


def test_mds_connection_status_api_v1():
    assert reverse("market:mds_connection_status_api_v1") == f"/market/api/v1/mds_connection_status/"
    assert (
        resolve(f"/market/api/v1/mds_connection_status/").view_name
        == "market:mds_connection_status_api_v1"
    )


def test_oms_connection_status_api_v1():
    assert reverse("market:oms_connection_status_api_v1") == f"/market/api/v1/oms_connection_status/"
    assert (
        resolve(f"/market/api/v1/oms_connection_status/").view_name
        == "market:oms_connection_status_api_v1"
    )


def test_market_status_api_v1():
    assert reverse("market:market_status_api_v1") == f"/market/api/v1/status/"
    assert (
        resolve(f"/market/api/v1/status/").view_name
        == "market:market_status_api_v1"
    )


def test_security_autocomplete_view():
    assert reverse("market:autocomplete") == f"/market/autocomplete/"
    assert (
        resolve(f"/market/autocomplete/").view_name
        == "market:autocomplete"
    )
