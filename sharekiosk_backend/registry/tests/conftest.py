from collections import OrderedDict
from unittest import mock

import pytest
import requests


@pytest.fixture
def get_holdings_sample():
    return [
        {
            "ClientID": "1108682",
            "Account": "3724631",
            "BrokerID": "A_TRADE",
            "LastUpdateTime": r"\/Date(1537961150000)\/",  # noqa
            "Status": 1,
            "CashBalance": 0,
            "AvailableCash": 0,
            "LockedCash": 0,
            "SecurityID": "ZAE400000010",
            "Symbol": "4ANWK",
            "TotalSecurityBalance": 14,
            "AvailableSecuirtyBalance": 14,
            "LockedSecurityBalance": 0,
        },
        {
            "ClientID": "1108682",
            "Account": "3724631",
            "BrokerID": "A_TRADE",
            "LastUpdateTime": r"\/Date(1537961150000)\/",  # noqa
            "Status": 1,
            "CashBalance": 0,
            "AvailableCash": 0,
            "LockedCash": 0,
            "SecurityID": "ZAE400000028",
            "Symbol": "4ANWKH",
            "TotalSecurityBalance": 11267,
            "AvailableSecuirtyBalance": 11267,
            "LockedSecurityBalance": 0,
        },
        {
            "ClientID": "1108682",
            "Account": "3724631",
            "BrokerID": "A_TRADE",
            "LastUpdateTime": r"\/Date(1537961150000)\/",  # noqa
            "Status": 1,
            "CashBalance": 137.15,
            "AvailableCash": 137.15,
            "LockedCash": 0,
            "SecurityID": "CASHFUND",
            "Symbol": "CashFund",
            "TotalSecurityBalance": 0,
            "AvailableSecuirtyBalance": 0,
            "LockedSecurityBalance": 0,
        },
    ]


@pytest.fixture
def get_transactions_sample():
    return [
        {
            "ClientID": "1116538",
            "Account": "3732492",
            "BrokerID": "11339",
            "BrokerRepID": "11339",
            "LastUpdateTime": r"\/Date(1531744788000)\/",  # noqa
            "SecurityID": "CASHFUND",
            "Symbol": "Cash Fund",
            "TransactionTypeID": 1,
            "ReportingCode": "Investment",
            "TransactionDescription": "Cash Deposit",
            "TransactionDate": r"\/Date(1531692000000)\/",  # noqa
            "TransactionQunatity": 150000.000000,
            "TransactionPrice": 1.000000,
            "TradeID": "0000013740",
        },
        {
            "ClientID": "1116538",
            "Account": "3732492",
            "BrokerID": "11339",
            "BrokerRepID": "11341",
            "LastUpdateTime": r"\/Date(1531744788000)\/",  # noqa
            "SecurityID": "CASHFUND",
            "Symbol": "Cash Fund",
            "TransactionTypeID": 1,
            "ReportingCode": "Redemption",
            "TransactionDescription": "Security Sale Proceeds",
            "TransactionDate": r"\/Date(1533074400000)\/",  # noqa
            "TransactionQunatity": 20.000000,
            "TransactionPrice": 1.000000,
            "TradeID": "1282",
        },
    ]


@pytest.fixture
def security_holders_response_success():
    mock_response = mock.Mock(spec=requests.Response)
    mock_response.content = '{"success":true,"data":{"country_of_domicile_code":"ZA","id":"123","investor_type":0,"corporation_type":0,"title":0,"first_name":"John","surname":"Doe","id_type":1,"email":"john.doen@nowhere.com","status":0,"corporation_name":"","date_of_birth":"1977-03-17","gender":0,"id_number":"7703175014085","tax_number":"None","tax_rate":20,"cell_phone_number":"+27831234567","residential_address":"Some street","residential_address_city":"Some city","ward":"Some province","postal_address":"Some PO Box","postal_address_city":"Some city","postal_code":"0095","nationality":"ZA","country_of_domicile":197,"communication_preference":0,"bank_name":"","branch_code":"","branch_name":"","account_name":"","account_type":"","account_number":"","wauc":0,"dwt_exempt_code":"","dwt_override_percent":20,"receive_announcements_preference":0,"fica_status":false,"created_by":"DEMO_BROKER"},"status":200,"url":"/security_holders"}'.encode(  # noqa E502
        "UTF-8"
    )
    mock_response.status_code = 200
    mock_response.reason = "OK"
    mock_response.headers = {"content-type": "application/json"}

    return mock_response


@pytest.fixture
def cash_instruction_withdrawal_success():
    return OrderedDict(
        [
            (
                "CashInstruction",
                OrderedDict(
                    [
                        ("ClientID", "1143189"),
                        ("Account", "3759143"),
                        ("BrokerID", "A_TRADE"),
                        ("BrokerRepID", "TEST_REM"),
                        ("InstructionType", 2),
                        ("DepositDate", ""),
                        ("DepRefNo", ""),
                        ("DepositAmt", 0.00),
                        ("WithdrawalAmt", 100.00),
                    ]
                ),
            ),
            ("ResponseId", 8601),
            ("Result", 1),
            ("Reason", None),
        ]
    )


@pytest.fixture
def cash_instruction_withdrawal_failure(cash_instruction_withdrawal_success):
    failed_withdrawal = cash_instruction_withdrawal_success.copy()
    failed_withdrawal["Result"] = 0
    failed_withdrawal["Reason"] = "Some registry stated reason."

    return failed_withdrawal
