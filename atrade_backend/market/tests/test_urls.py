from django.urls import reverse, resolve
from faker import Faker


def test_security_autocomplete_view():
    assert reverse("market:autocomplete") == f"/market/autocomplete/"
    assert (
        resolve(f"/market/autocomplete/").view_name
        == "market:autocomplete"
    )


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
