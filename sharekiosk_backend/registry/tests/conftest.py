from collections import OrderedDict

import pytest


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
