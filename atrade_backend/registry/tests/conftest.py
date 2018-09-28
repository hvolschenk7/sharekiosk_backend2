import pytest


@pytest.fixture
def get_holdings_sample():
    return [
        {
            "ClientID": "1108682",
            "Account": "3724631",
            "BrokerID": "A_TRADE",
            "LastUpdateTime": "/Date(1537961150000)/",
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
            "LastUpdateTime": "/Date(1537961150000)/",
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
            "LastUpdateTime": "/Date(1537961150000)/",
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
