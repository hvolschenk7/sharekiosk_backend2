from collections import OrderedDict
from unittest import mock

import pytest
import requests


@pytest.fixture
def get_accounts_sample():
    sample_response = {
        "success": True,
        "data": [
            {
                "id": "1128407",
                "firm_abbrev": "ATR",
                "raw_id": "ATR1128407",
                "available_cash": 110943.74,
                "security_holder_id": "37",
                "firm_id": "A_TRADE",
                "display_name": "1128407",
                "currency": "ZAR",
                "status": 2,
                "net_asset_value": 110943.74,
                "available_margin": 110943.74,
                "used_margin": 0,
                "balance": 110943.74,
                "rpl": 0,
                "upl": 0,
                "total_position_value": 0,
                "initial_margin": 0,
                "maintenance_margin": 0,
                "locked_cash": 0,
                "client_group_code": 2,
                "create_ts": "2020-04-21T10:21:55.260Z",
                "update_ts": "2020-05-26T06:30:07.400Z",
                "open_date": "2020-04-21T10:21:55.260Z",
                "close_date": "2020-05-26T06:30:07.400Z",
            },
            {
                "id": "1108411",
                "firm_abbrev": "ATR",
                "raw_id": "ATR1108411",
                "available_cash": 50361.2,
                "security_holder_id": "6",
                "firm_id": "A_TRADE",
                "display_name": "1108411",
                "currency": "ZAR",
                "status": 2,
                "net_asset_value": 50361.2,
                "available_margin": 50361.2,
                "used_margin": 0,
                "balance": 50361.2,
                "rpl": 0,
                "upl": 0,
                "total_position_value": 0,
                "initial_margin": 0,
                "maintenance_margin": 0,
                "locked_cash": 0,
                "client_group_code": 2,
                "create_ts": "2020-04-21T10:21:45.207Z",
                "update_ts": "2020-05-26T06:30:06.080Z",
                "open_date": "2020-04-21T10:21:45.207Z",
                "close_date": "2020-05-26T06:30:06.080Z",
            },
            {
                "id": "1178405",
                "firm_abbrev": "ATR",
                "raw_id": "ATR1178405",
                "available_cash": 327354.05,
                "security_holder_id": "44",
                "firm_id": "A_TRADE",
                "display_name": "1178405",
                "currency": "ZAR",
                "status": 2,
                "net_asset_value": 327354.05,
                "available_margin": 327354.05,
                "used_margin": 0,
                "balance": 327354.05,
                "rpl": 0,
                "upl": 0,
                "total_position_value": 0,
                "initial_margin": 0,
                "maintenance_margin": 0,
                "locked_cash": 0,
                "client_group_code": 2,
                "create_ts": "2020-04-23T13:51:37.957Z",
                "update_ts": "2020-05-26T06:30:07.130Z",
                "open_date": "2020-04-23T13:51:37.957Z",
                "close_date": "2020-05-26T06:30:07.130Z",
            },
        ],
        "status": 200,
        "url": "/accounts",
    }

    return sample_response


@pytest.fixture
def get_positions_sample():
    sample_response = {
        "success": True,
        "data": [
            {
                "account_id": "1128407",
                "available_qty": 40,
                "firm_id": "ATRADE",
                "security_holder_id": "37",
                "issuer_id": "NWK",
                "exchange": "4AXT Showcase",
                "symbol": "4ANWK",
                "position_key": "ATR1128407;4ANWK;4AXT Showcase;0;;",
                "qty": 40,
                "security_id": "1000000149",
                "sec_type": 4,
                "value": 163.6,
                "average_price": 4.1,
                "unrealized_p_l": 0,
                "realized_p_l": 0,
                "wrk_buys": 0,
                "wrk_sells": 0,
                "wrk_buy_orders": 0,
                "wrk_sell_orders": 0,
                "locked_cash": 0,
                "locked_qty": 0,
                "materialized_qty": 0,
                "unsettled_qty": 0,
                "create_ts": "2020-04-29T13:53:46.917Z",
                "update_ts": "2020-05-26T08:30:09.300Z",
            },
            {
                "account_id": "1108411",
                "available_qty": 0,
                "firm_id": "ATRADE",
                "security_holder_id": "6",
                "issuer_id": "ASSUPOL_HOLDINGS_LIMITED",
                "exchange": "4AXT Showcase",
                "symbol": "4AASP",
                "position_key": "ATR1108411;4AASP;4AXT Showcase;0;;",
                "qty": 0,
                "security_id": "1000000160",
                "sec_type": 4,
                "value": 0,
                "average_price": 0,
                "unrealized_p_l": 0,
                "realized_p_l": 0,
                "wrk_buys": 0,
                "wrk_sells": 0,
                "wrk_buy_orders": 0,
                "wrk_sell_orders": 0,
                "locked_cash": 0,
                "locked_qty": 0,
                "materialized_qty": 0,
                "unsettled_qty": 0,
                "create_ts": "2020-04-23T11:29:09.063Z",
                "update_ts": "2020-05-26T08:30:09.133Z",
            },
            {
                "account_id": "1108411",
                "available_qty": 0,
                "firm_id": "ATRADE",
                "security_holder_id": "6",
                "issuer_id": "NWK",
                "exchange": "4AXT Showcase",
                "symbol": "4ANWK",
                "position_key": "ATR1108411;4ANWK;4AXT Showcase;0;;",
                "qty": 0,
                "security_id": "1000000149",
                "sec_type": 4,
                "value": 0,
                "average_price": 0,
                "unrealized_p_l": 0,
                "realized_p_l": 0,
                "wrk_buys": 0,
                "wrk_sells": 0,
                "wrk_buy_orders": 0,
                "wrk_sell_orders": 0,
                "locked_cash": 0,
                "locked_qty": 0,
                "materialized_qty": 0,
                "unsettled_qty": 0,
                "create_ts": "2020-04-24T10:03:09.747Z",
                "update_ts": "2020-05-26T08:30:09.150Z",
            },
        ],
        "status": 200,
        "url": "/positions?params=firm_id",
    }

    return sample_response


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
    mock_response = mock.Mock(spec=requests.Response)
    mock_response.content = '{"success":true,"data":[{"account_id":"1178402","id":"2","firm_id":"ATRADE","security_id":"1000000190","symbol":"4ADNEI","report_code":0,"description":0,"transaction_date":"2020-04-23T13:56:00.160Z","type":16,"sub_type":0,"amount":250000,"balance":0,"locked_cash":0,"net_asset_value":0,"account_transfer_id":"17","security_holder_id":"41"},{"account_id":"1188404","id":"3","firm_id":"ATRADE","report_code":0,"description":0,"transaction_date":"2020-04-23T14:00:07.347Z","type":1,"sub_type":0,"amount":600000,"balance":600000,"locked_cash":0,"net_asset_value":600000,"security_holder_id":"47"},{"account_id":"1108405","id":"8","firm_id":"ATRADE","trader_id":"DEMO_TRADER_1","security_id":"1000000186","symbol":"4ADNWI","report_code":0,"description":0,"transaction_date":"2020-04-27T18:10:37.837Z","qty":25,"price":129000,"trade_id":"157","type":5,"sub_type":8,"amount":63.85,"balance":120000,"locked_cash":79485.24,"net_asset_value":120000,"security_holder_id":"9"},{"account_id":"1108405","id":"9","firm_id":"ATRADE","trader_id":"DEMO_TRADER_1","security_id":"1000000186","symbol":"4ADNWI","report_code":0,"description":0,"transaction_date":"2020-04-27T18:10:37.840Z","qty":25,"price":129000,"trade_id":"157","type":5,"sub_type":5,"amount":80.62,"balance":120000,"locked_cash":79485.24,"net_asset_value":120000,"security_holder_id":"9"},{"account_id":"1108401","id":"10","firm_id":"ATRADE","report_code":0,"description":0,"transaction_date":"2020-05-13T07:27:44.597Z","type":19,"sub_type":0,"amount":60000,"balance":500000,"locked_cash":9638.8,"net_asset_value":719000,"security_holder_id":"1"}],"status":200,"url":"/security_holders"}'.encode(  # noqa E502
        "UTF-8"
    )
    mock_response.status_code = 200
    mock_response.reason = "OK"
    mock_response.headers = {"content-type": "application/json"}

    return mock_response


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
