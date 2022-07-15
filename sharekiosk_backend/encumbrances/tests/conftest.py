import pytest
import requests

from unittest import mock


from .factories import (
    IndividualEncumbranceFactory,
)


@pytest.fixture
def encumbrance_individual():
    return IndividualEncumbranceFactory.create()


@pytest.fixture
def encumbrances_response_success():
    mock_response = mock.Mock(spec=requests.Response)
    mock_response.content = b'{"success": true, "data": [' \
                            b'{"id": "4", "date_from": "2017-09-27T00:00:00.000Z", "date_to": ' \
                            b'"2106-02-07T06:28:15.000Z", "sessionary_details": "SESSION", "sessionary_phone": ' \
                            b'"186331160", "status": 1, "create_ts": "2020-07-24T21:14:17.000Z", "update_ts": ' \
                            b'"2021-02-16T13:44:06.000Z", "items": [{"account_raw_id": "SHA1143071", "account": ' \
                            b'"1143071", "id": "4", "sec_id": "1000000146", "qty": 2912}]},' \
                            b'{"id": "5", "date_from": "2017-09-27T00:00:00.000Z", "date_to": ' \
                            b'"2106-02-07T06:28:15.000Z", "sessionary_details": "SESSION", "sessionary_phone": ' \
                            b'"186331160", "status": 1, "create_ts": "2020-07-24T21:14:17.000Z", "update_ts": ' \
                            b'"2021-02-16T13:44:06.000Z", "items": [{"account_raw_id": "SHA1110264", "account": ' \
                            b'"1110264", "id": "5", "sec_id": "1000000146", "qty": 5027}]},' \
                            b'{"id": "6", "date_from": "2017-09-27T00:00:00.000Z", "date_to": ' \
                            b'"2106-02-07T06:28:15.000Z", "sessionary_details": "SESSION", "sessionary_phone": ' \
                            b'"186331160", "status": 1, "create_ts": "2020-07-24T21:14:17.000Z", "update_ts": ' \
                            b'"2021-02-16T13:44:06.000Z", "items": [{"account_raw_id": "SHA1110256", "account": ' \
                            b'"1110256", "id": "6", "sec_id": "1000000146", "qty": 21965}]}], ' \
                            b'"status": 200, ' \
                            b'"url": "/encumbrances"}'  # noqa E501
    mock_response.status_code = 200
    mock_response.reason = "OK"
    mock_response.headers = {"content-type": "application/json"}

    return mock_response
