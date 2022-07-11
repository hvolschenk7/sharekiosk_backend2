import faker

from django.urls import reverse, resolve


def test_get_all_encumbrances_api():
    assert reverse("encumbrances:encumbrance_create") == "/encumbrances/api/v2/encumbrance/"
    assert resolve("/encumbrances/api/v2/encumbrance/").view_name == "encumbrances:encumbrance_create"


def test_get_one_encumbrance_api(encumbrance_individual):
    assert reverse(
        "encumbrances:encumbrance_update",
        kwargs={"pk": encumbrance_individual.id}) == f"/encumbrances/api/v2/encumbrance/{encumbrance_individual.id}/"
    assert (
        resolve(
            f"/encumbrances/api/v2/encumbrance/{encumbrance_individual.id}/"
        ).view_name == "encumbrances:encumbrance_update"
    )


def test_get_encumbrance_by_account_api(encumbrance_individual):
    assert reverse(
        "encumbrances:encumbrance_read",
        kwargs={"account": encumbrance_individual.account_id}) == f"/encumbrances/api/v2/encumbrance/account/" \
                                                                  f"{encumbrance_individual.account_id}/"
    assert (
        resolve(
            f"/encumbrances/api/v2/encumbrance/account/{encumbrance_individual.account_id}/"
            f"").view_name == "encumbrances:encumbrance_read"
    )


def test_get_encumbrance_by_account_and_by_id_api(encumbrance_individual):
    assert reverse(
        "encumbrances:encumbrance_read_one",
        kwargs={"account": encumbrance_individual.account_id, "pk": encumbrance_individual.id}) \
           == f"/encumbrances/api/v2/encumbrance/account/{encumbrance_individual.account_id}/{encumbrance_individual.id}/"
    assert (
        resolve(
            f"/encumbrances/api/v2/encumbrance/account/{encumbrance_individual.account_id}/"
            f"{encumbrance_individual.id}/").view_name == "encumbrances:encumbrance_read_one"
    )




