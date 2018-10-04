from django.urls import reverse, resolve
from faker import Faker


def test_balance():
    assert reverse("clickatell:balance") == f"/clickatell/api/v1/balance/"
    assert resolve(f"/clickatell/api/v1/balance/").view_name == "clickatell:balance"


def test_otp():
    fake = Faker()
    uuid = fake.uuid4()
    assert (
        reverse("clickatell:otp", kwargs={"uuid": uuid}) == f"/clickatell/api/v1/otp/{uuid}/"
    )
    assert resolve(f"/clickatell/api/v1/otp/{uuid}/").view_name == "clickatell:otp"
