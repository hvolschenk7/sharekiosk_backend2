import pytest


@pytest.fixture
def balance_sample():
    return {"balance": 83.67873, "currency": "ZAR"}


@pytest.fixture
def messages_sample():
    return {
        "messages": [
            {
                "apiMessageId": "bf76857656484817afba89db6214ea69",
                "accepted": True,
                "to": "2413295878",
                "errorCode": None,
                "error": None,
                "errorDescription": None,
            }
        ],
        "errorCode": None,
        "error": None,
        "errorDescription": None,
        "result": "Sent OTP '9489' to +241 3 29 58 78.",
    }
