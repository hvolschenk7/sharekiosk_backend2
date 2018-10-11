from django.urls import reverse, resolve
from faker import Faker


def test_balance():
    assert reverse("clickatell:balance_api_v1") == f"/clickatell/api/v1/balance/"
    assert (
        resolve(f"/clickatell/api/v1/balance/").view_name == "clickatell:balance_api_v1"
    )


def test_otp():
    fake = Faker()
    uuid = fake.uuid4()
    assert (
        reverse("clickatell:otp_api_v1", kwargs={"uuid": uuid})
        == f"/clickatell/api/v1/otp/{uuid}/"
    )
    assert (
        resolve(f"/clickatell/api/v1/otp/{uuid}/").view_name == "clickatell:otp_api_v1"
    )
