from django.urls import reverse, resolve


def test_security_list_view_v1():
    assert (
        reverse("market:security_list_view_v1")
        == f"/market/api/v1/securities/"
    )
    assert (
        resolve(f"/market/api/v1/securities/").view_name
        == "market:security_list_view_v1"
    )
