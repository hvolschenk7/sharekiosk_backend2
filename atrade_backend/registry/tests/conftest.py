from collections import OrderedDict

import pytest


@pytest.fixture
def get_holdings_sample():
    return [
        {
            "ClientID": "1108682",
            "Account": "3724631",
            "BrokerID": "A_TRADE",
            "LastUpdateTime": "\/Date(1537961150000)\/",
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
            "LastUpdateTime": "\/Date(1537961150000)\/",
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
            "LastUpdateTime": "\/Date(1537961150000)\/",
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
            "LastUpdateTime": "\/Date(1531744788000)\/",
            "SecurityID": "CASHFUND",
            "Symbol": "Cash Fund",
            "TransactionTypeID": 1,
            "ReportingCode": "Investment",
            "TransactionDescription": "Cash Deposit",
            "TransactionDate": "\/Date(1531692000000)\/",
            "TransactionQunatity": 150000.000000,
            "TransactionPrice": 1.000000,
            "TradeID": "0000013740",
        },
        {
            "ClientID": "1116538",
            "Account": "3732492",
            "BrokerID": "11339",
            "BrokerRepID": "11341",
            "LastUpdateTime": "\/Date(1531744788000)\/",
            "SecurityID": "CASHFUND",
            "Symbol": "Cash Fund",
            "TransactionTypeID": 1,
            "ReportingCode": "Redemption",
            "TransactionDescription": "Security Sale Proceeds",
            "TransactionDate": "\/Date(1533074400000)\/",
            "TransactionQunatity": 20.000000,
            "TransactionPrice": 1.000000,
            "TradeID": "1282",
        },
    ]


@pytest.fixture
def create_update_client_success():
    return OrderedDict(
        [
            (
                "Client",
                OrderedDict(
                    [
                        ("ClientID", "1143189"),
                        ("Account", "3759143"),
                        ("BrokerID", "A_TRADE"),
                    ]
                ),
            ),
            ("ResponseId", 8601),
            ("Result", 1),
            ("Reason", None),
        ]
    )
