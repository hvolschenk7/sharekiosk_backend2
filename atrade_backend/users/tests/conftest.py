import pytest


@pytest.fixture
def zanibal_user_data_sample():
    return {
        "active": True,
        "emailAddress1": "john.doe@nowhere.com",
        "forcePasswordReset": False,
        "portalPassword": "1234pass!",
        "portalUserName": "jdoe",
        "secretAnswer": "Ford",
        "secretQuestion": "What is the make of your first car?",
    }
