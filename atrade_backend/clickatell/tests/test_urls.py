from django.urls import reverse, resolve
from faker import Faker


def test_balance():
    assert (
        reverse("clickatell:balance")
        == f"/clickatell/balance/"
    )
    assert (
        resolve(f"/clickatell/balance/").view_name
        == "clickatell:balance"
    )


def test_otp():
    fake = Faker()
    uuid = fake.uuid4()
    assert reverse("clickatell:otp", kwargs={"uuid": uuid}) == f"/clickatell/otp/{uuid}/"
    assert resolve(f"/clickatell/otp/{uuid}/").view_name == "clickatell:otp"
