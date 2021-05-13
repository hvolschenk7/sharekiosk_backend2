from unittest.mock import MagicMock

import pytest
from wtfix.apps.parsers import RawMessageParserApp
from wtfix.apps.wire import DecoderApp
from wtfix.conf import ConnectionSettings
from wtfix.protocol.contextlib import connection, connection_manager

from wtfix.core import utils
from wtfix.message.collections import Group
from wtfix.message.message import generic_message_factory
from wtfix.pipeline import BasePipeline


@pytest.fixture
def base_pipeline():
    # Configures a basic pipeline based on the active connection context
    pipeline = MagicMock(BasePipeline)
    pipeline.settings = ConnectionSettings(connection.name)

    return pipeline


@pytest.fixture
@connection_manager(name="order_management")
def order_management_pipeline():
    pipeline = MagicMock(BasePipeline)
    pipeline.settings = ConnectionSettings(connection.name)

    return pipeline


@pytest.fixture
def decoder_app(base_pipeline):
    return DecoderApp(base_pipeline)


@pytest.fixture
def order_management_decoder_app(order_management_pipeline):
    return DecoderApp(order_management_pipeline)


@pytest.fixture
def msg_parser_app(base_pipeline):
    parser = RawMessageParserApp(base_pipeline)
    parser.add_group_templates(base_pipeline.settings.GROUP_TEMPLATES)

    return parser


@pytest.fixture
def order_management_msg_parser_app(order_management_pipeline):
    parser = RawMessageParserApp(order_management_pipeline)
    parser.add_group_templates(order_management_pipeline.settings.GROUP_TEMPLATES)

    return parser


@pytest.fixture
def sample_raw_d_msg():
    """
    :return: Actual SecurityDefinition (d) FIX message received from 4AX staging server
    """
    return b"8=FIX.4.4\x019=684\x0135=d\x0134=4\x0149=market_data\x0152=20181228-12:51:09.971\x0156=ATRADE\x01128=ATRADE\x0115=ZAR\x0148=1000000160\x0153=366952971\x0155=4AASP\x01100=4AXT Showcase\x01106=ASSUPOL_HOLDINGS_LIMITED\x01107=ASSUPOL HOLDINGS ORDINARY SHARE\x01167=CS\x01207=4AXT Showcase\x01264=5\x01320=5947d8188df345be9fb2b14a5f43de53\x01322=28\x01323=4\x01326=24\x01393=8\x01454=1\x01455=4AASP\x01456=001\x01562=1\x01730=1200\x01864=1\x01865=5\x01866=20180613\x011145=18:00:00\x011142=1\x011147=1\x011215=1\x011217=4\x011216=ZAE400000051\x019901=1\x019902=100\x019903=0.010000\x019905=0\x019911=100\x019912=1000\x019913=100\x019914=0\x019917=1\x019952=South African Equities\x019953=0\x019954=4AX_Schedule\x019955=4AX_Security_schedule\x0110192=7.6500000000000004\x0110197=1200\x0110198=Insurance\x0110199=ZA209395\x0110212=1200\x0110213=0\x0110214=0\x0110561=1\x0116458=0\x0110=013\x01"  # noqa


@pytest.fixture
@pytest.mark.asyncio
async def sample_d_msg(decoder_app, msg_parser_app, sample_raw_d_msg):
    """
    :return: A parsed SecurityDefinition (d) FIX message, based on sample received from 4AX staging server
    """
    await msg_parser_app.initialize()

    rm = decoder_app.on_receive(
        sample_raw_d_msg
    )  # Pre-process message as would be the case in normal pipeline

    return msg_parser_app.on_receive(rm)


@pytest.fixture
def d_msg():
    """
    Security Definition message (MsgType "d")
    """
    security_definition_message = generic_message_factory(
        (
            connection.protocol.Tag.MsgType,
            connection.protocol.MsgType.SecurityDefinition,
        ),
        (connection.protocol.Tag.Currency, "ZAR"),
        (connection.protocol.Tag.SecurityID, "1000000001"),
        (connection.protocol.Tag.Quantity, 100_000_000),
        (connection.protocol.Tag.Symbol, "TEST"),
        (connection.protocol.Tag.SettlType, 3),
        (connection.protocol.Tag.ExDestination, "4AX"),
        (connection.protocol.Tag.Issuer, "ISSUER1"),
        (connection.protocol.Tag.SecurityDesc, "TEST"),
        (connection.protocol.Tag.SecurityType, "CS"),
        (connection.protocol.Tag.SecurityExchange, "4AX"),
        # (Tag.IssueDate, "20160702"),
        (connection.protocol.Tag.MarketDepth, 5),
        (connection.protocol.Tag.SecurityTradingStatus, 24),  # Open
        (connection.protocol.Tag.MinTradeVol, 1),
        (connection.protocol.Tag.SettlPrice, 1000),
        (9901, 1),
        (9902, 100),
        (9903, 0.010_000),
        (9905, 0),
        (9911, 100),
        (9912, 1000),
        (9913, 100),
        (9914, 0),
        (9917, 1),
        (9952, "South African Equities"),
        (9953, 0),
        (9954, "4AX_SCHEDULE"),
        (9955, "4AX_Security_schedule"),
        (10192, 7.650_000_000_000_000_4),
        (10196, "72333.0000000"),
        (10197, 1200),
        (10198, ""),
        (10199, "ZA209359"),
        (10212, 1200),
        (10213, 0),
        (10214, 0),
        (10561, 1),
        (16458, 0),
        (10200, "Y"),
    )

    security_definition_message.NoSecurityAltID = Group(
        (connection.protocol.Tag.NoSecurityAltID, 1),
        (connection.protocol.Tag.SecurityAltID, "TEST Desc"),
        (connection.protocol.Tag.SecurityAltIDSource, "001"),
        template=[
            connection.protocol.Tag.SecurityAltID,
            connection.protocol.Tag.SecurityAltIDSource,
        ],
    )

    security_definition_message.NoEvents = Group(
        (connection.protocol.Tag.NoEvents, 1),
        (connection.protocol.Tag.EventType, 5),
        (connection.protocol.Tag.EventDate, "20160712"),
        (connection.protocol.Tag.EventTime, "16:00:00"),
        template=[
            connection.protocol.Tag.EventType,
            connection.protocol.Tag.EventDate,
            connection.protocol.Tag.EventTime,
            connection.protocol.Tag.UnitOfMeasureQty,
        ],
    )

    security_definition_message.DerivativeSecurityIDGroup = Group(
        (connection.protocol.Tag.DerivativeSecurityIDGroup, 1),
        (connection.protocol.Tag.DerivativeSecurityIDSource, 4),
        (connection.protocol.Tag.DerivativeSecurityID, "ZAE400000"),
        template=[
            connection.protocol.Tag.DerivativeSecurityIDSource,
            connection.protocol.Tag.DerivativeSecurityID,
        ],
    )

    return security_definition_message


@pytest.fixture
def sample_raw_w_historical_msg():
    """
    :return: Actual MarketDataSnapshotFullRefresh (W) FIX message received from 4AX staging server
    """
    return b"8=FIX.4.4\x019=8934\x0135=W\x0134=13\x0149=market_data\x0152=20181228-13:25:06.515\x0156=ATRADE\x0148=1000000160\x01262=0\x01263=h\x01267=1\x01269=2\x01268=483\x01269=4\x01270=865\x01269=7\x01270=865\x01269=8\x01270=865\x01269=5\x01270=865\x01269=B\x01270=1600\x01269=v\x01270=13840\x01269=s\x01272=20180613\x01273=00:00:00\x01269=4\x01270=865\x01269=7\x01270=865\x01269=8\x01270=865\x01269=5\x01270=865\x01269=B\x01270=6654\x01269=v\x01270=57557.1\x01269=s\x01272=20180614\x01273=00:00:00\x01269=4\x01270=900\x01269=7\x01270=900\x01269=8\x01270=900\x01269=5\x01270=900\x01269=B\x01270=422\x01269=v\x01270=3798\x01269=s\x01272=20180615\x01273=00:00:00\x01269=4\x01270=901\x01269=7\x01270=901\x01269=8\x01270=900\x01269=5\x01270=901\x01269=B\x01270=1256\x01269=v\x01270=11308\x01269=s\x01272=20180618\x01273=00:00:00\x01269=4\x01270=910\x01269=7\x01270=910\x01269=8\x01270=910\x01269=5\x01270=910\x01269=B\x01270=1056\x01269=v\x01270=9609.6\x01269=s\x01272=20180619\x01273=00:00:00\x01269=4\x01270=-2147483648\x01269=7\x01270=-2147483648\x01269=8\x01270=-2147483648\x01269=5\x01270=-2147483648\x01269=B\x01270=0\x01269=v\x01270=0\x01269=s\x01272=20180620\x01273=00:00:00\x01269=4\x01270=915\x01269=7\x01270=915\x01269=8\x01270=915\x01269=5\x01270=915\x01269=B\x01270=1000\x01269=v\x01270=9150\x01269=s\x01272=20180621\x01273=00:00:00\x01269=4\x01270=915\x01269=7\x01270=915\x01269=8\x01270=890\x01269=5\x01270=890\x01269=B\x01270=19000\x01269=v\x01270=171180.5\x01269=s\x01272=20180622\x01273=00:00:00\x01269=4\x01270=900\x01269=7\x01270=900\x01269=8\x01270=900\x01269=5\x01270=900\x01269=B\x01270=875\x01269=v\x01270=7875\x01269=s\x01272=20180625\x01273=00:00:00\x01269=4\x01270=915\x01269=7\x01270=915\x01269=8\x01270=910\x01269=5\x01270=910\x01269=B\x01270=43502\x01269=v\x01270=397181.4\x01269=s\x01272=20180626\x01273=00:00:00\x01269=4\x01270=-2147483648\x01269=7\x01270=-2147483648\x01269=8\x01270=-2147483648\x01269=5\x01270=-2147483648\x01269=B\x01270=0\x01269=v\x01270=0\x01269=s\x01272=20180627\x01273=00:00:00\x01269=4\x01270=921\x01269=7\x01270=921\x01269=8\x01270=920\x01269=5\x01270=920\x01269=B\x01270=26170\x01269=v\x01270=240775.7\x01269=s\x01272=20180628\x01273=00:00:00\x01269=4\x01270=-2147483648\x01269=7\x01270=-2147483648\x01269=8\x01270=-2147483648\x01269=5\x01270=-2147483648\x01269=B\x01270=0\x01269=v\x01270=0\x01269=s\x01272=20180629\x01273=00:00:00\x01269=4\x01270=-2147483648\x01269=7\x01270=-2147483648\x01269=8\x01270=-2147483648\x01269=5\x01270=-2147483648\x01269=B\x01270=0\x01269=v\x01270=0\x01269=s\x01272=20180702\x01273=00:00:00\x01269=4\x01270=920\x01269=7\x01270=950\x01269=8\x01270=920\x01269=5\x01270=950\x01269=B\x01270=51822\x01269=v\x01270=491819.2\x01269=s\x01272=20180703\x01273=00:00:00\x01269=4\x01270=1000\x01269=7\x01270=1000\x01269=8\x01270=1000\x01269=5\x01270=1000\x01269=B\x01270=10210\x01269=v\x01270=102100\x01269=s\x01272=20180704\x01273=00:00:00\x01269=4\x01270=-2147483648\x01269=7\x01270=-2147483648\x01269=8\x01270=-2147483648\x01269=5\x01270=-2147483648\x01269=B\x01270=0\x01269=v\x01270=0\x01269=s\x01272=20180705\x01273=00:00:00\x01269=4\x01270=1000\x01269=7\x01270=1000\x01269=8\x01270=970\x01269=5\x01270=1000\x01269=B\x01270=24952\x01269=v\x01270=245020\x01269=s\x01272=20180706\x01273=00:00:00\x01269=4\x01270=965\x01269=7\x01270=965\x01269=8\x01270=965\x01269=5\x01270=965\x01269=B\x01270=10000\x01269=v\x01270=96500\x01269=s\x01272=20180709\x01273=00:00:00\x01269=4\x01270=-2147483648\x01269=7\x01270=-2147483648\x01269=8\x01270=-2147483648\x01269=5\x01270=-2147483648\x01269=B\x01270=0\x01269=v\x01270=0\x01269=s\x01272=20180713\x01273=00:00:00\x01269=4\x01270=-2147483648\x01269=7\x01270=-2147483648\x01269=8\x01270=-2147483648\x01269=5\x01270=-2147483648\x01269=B\x01270=0\x01269=v\x01270=0\x01269=s\x01272=20180716\x01273=00:00:00\x01269=4\x01270=-2147483648\x01269=7\x01270=-2147483648\x01269=8\x01270=-2147483648\x01269=5\x01270=-2147483648\x01269=B\x01270=0\x01269=v\x01270=0\x01269=s\x01272=20180717\x01273=00:00:00\x01269=4\x01270=980\x01269=7\x01270=980\x01269=8\x01270=980\x01269=5\x01270=980\x01269=B\x01270=20\x01269=v\x01270=196\x01269=s\x01272=20180718\x01273=00:00:00\x01269=4\x01270=980\x01269=7\x01270=980\x01269=8\x01270=980\x01269=5\x01270=980\x01269=B\x01270=50\x01269=v\x01270=490\x01269=s\x01272=20180719\x01273=00:00:00\x01269=4\x01270=984\x01269=7\x01270=984\x01269=8\x01270=980\x01269=5\x01270=980\x01269=B\x01270=9\x01269=v\x01270=88.49\x01269=s\x01272=20180720\x01273=00:00:00\x01269=4\x01270=-2147483648\x01269=7\x01270=-2147483648\x01269=8\x01270=-2147483648\x01269=5\x01270=-2147483648\x01269=B\x01270=0\x01269=v\x01270=0\x01269=s\x01272=20180724\x01273=00:00:00\x01269=4\x01270=950\x01269=7\x01270=950\x01269=8\x01270=950\x01269=5\x01270=950\x01269=B\x01270=100\x01269=v\x01270=950\x01269=s\x01272=20180725\x01273=00:00:00\x01269=4\x01270=-2147483648\x01269=7\x01270=-2147483648\x01269=8\x01270=-2147483648\x01269=5\x01270=-2147483648\x01269=B\x01270=100\x01269=v\x01270=0\x01269=s\x01272=20180729\x01273=00:00:00\x01269=4\x01270=-2147483648\x01269=7\x01270=-2147483648\x01269=8\x01270=-2147483648\x01269=5\x01270=-2147483648\x01269=B\x01270=0\x01269=v\x01270=0\x01269=s\x01272=20180730\x01273=00:00:00\x01269=4\x01270=1200\x01269=7\x01270=1200\x01269=8\x01270=1200\x01269=5\x01270=1200\x01269=B\x01270=1\x01269=v\x01270=12\x01269=s\x01272=20180731\x01273=00:00:00\x01269=4\x01270=-2147483648\x01269=7\x01270=-2147483648\x01269=8\x01270=-2147483648\x01269=5\x01270=-2147483648\x01269=B\x01270=100\x01269=v\x01270=0\x01269=s\x01272=20180801\x01273=00:00:00\x01269=4\x01270=1000\x01269=7\x01270=1000\x01269=8\x01270=980\x01269=5\x01270=980\x01269=B\x01270=8120\x01269=v\x01270=81160\x01269=s\x01272=20180803\x01273=00:00:00\x01269=4\x01270=950\x01269=7\x01270=950\x01269=8\x01270=950\x01269=5\x01270=-2147483648\x01269=B\x01270=0\x01269=v\x01270=0\x01269=s\x01272=20180808\x01273=00:00:00\x01269=4\x01270=800\x01269=7\x01270=1095\x01269=8\x01270=800\x01269=5\x01270=805\x01269=B\x01270=100\x01269=v\x01270=901.2\x01269=s\x01272=20180815\x01273=00:00:00\x01269=4\x01270=930\x01269=7\x01270=930\x01269=8\x01270=175\x01269=5\x01270=175\x01269=B\x01270=25\x01269=v\x01270=207\x01269=s\x01272=20180816\x01273=00:00:00\x01269=4\x01270=1000\x01269=7\x01270=1000\x01269=8\x01270=1000\x01269=5\x01270=1000\x01269=B\x01270=1\x01269=v\x01270=10\x01269=s\x01272=20180910\x01273=00:00:00\x01269=4\x01270=1200\x01269=7\x01270=1200\x01269=8\x01270=1200\x01269=5\x01270=1200\x01269=B\x01270=375\x01269=v\x01270=4500\x01269=s\x01272=20180911\x01273=00:00:00\x01269=4\x01270=900\x01269=7\x01270=900\x01269=8\x01270=900\x01269=5\x01270=900\x01269=B\x01270=3000\x01269=v\x01270=27000\x01269=s\x01272=20180918\x01273=00:00:00\x01269=4\x01270=1100\x01269=7\x01270=1100\x01269=8\x01270=1100\x01269=5\x01270=1100\x01269=B\x01270=100\x01269=v\x01270=1100\x01269=s\x01272=20180920\x01273=00:00:00\x01269=4\x01270=1100\x01269=7\x01270=1100\x01269=8\x01270=1100\x01269=5\x01270=1100\x01269=B\x01270=200\x01269=v\x01270=0\x01269=s\x01272=20180921\x01273=00:00:00\x01269=4\x01270=-2147483648\x01269=7\x01270=-2147483648\x01269=8\x01270=-2147483648\x01269=5\x01270=-2147483648\x01269=B\x01270=0\x01269=v\x01270=0\x01269=s\x01272=20180925\x01273=00:00:00\x01269=4\x01270=1270\x01269=7\x01270=1270\x01269=8\x01270=1270\x01269=5\x01270=1270\x01269=B\x01270=100\x01269=v\x01270=5080\x01269=s\x01272=20180926\x01273=00:00:00\x01269=4\x01270=-2147483648\x01269=7\x01270=-2147483648\x01269=8\x01270=-2147483648\x01269=5\x01270=-2147483648\x01269=B\x01270=0\x01269=v\x01270=0\x01269=s\x01272=20180927\x01273=00:00:00\x01269=4\x01270=-2147483648\x01269=7\x01270=-2147483648\x01269=8\x01270=-2147483648\x01269=5\x01270=-2147483648\x01269=B\x01270=0\x01269=v\x01270=0\x01269=s\x01272=20180928\x01273=00:00:00\x01269=4\x01270=1270\x01269=7\x01270=1270\x01269=8\x01270=1270\x01269=5\x01270=1270\x01269=B\x01270=100\x01269=v\x01270=3810\x01269=s\x01272=20181001\x01273=00:00:00\x01269=4\x01270=900\x01269=7\x01270=900\x01269=8\x01270=900\x01269=5\x01270=900\x01269=B\x01270=200\x01269=v\x01270=5400\x01269=s\x01272=20181002\x01273=00:00:00\x01269=4\x01270=1050\x01269=7\x01270=1300\x01269=8\x01270=900\x01269=5\x01270=900\x01269=B\x01270=1450\x01269=v\x01270=16000\x01269=s\x01272=20181003\x01273=00:00:00\x01269=4\x01270=1100\x01269=7\x01270=1100\x01269=8\x01270=800\x01269=5\x01270=800\x01269=B\x01270=250\x01269=v\x01270=2300\x01269=s\x01272=20181004\x01273=00:00:00\x01269=4\x01270=2200\x01269=7\x01270=2200\x01269=8\x01270=2200\x01269=5\x01270=2200\x01269=B\x01270=1\x01269=v\x01270=22\x01269=s\x01272=20181016\x01273=00:00:00\x01269=4\x01270=-2147483648\x01269=7\x01270=-2147483648\x01269=8\x01270=-2147483648\x01269=5\x01270=-2147483648\x01269=B\x01270=0\x01269=v\x01270=2200\x01269=s\x01272=20181022\x01273=00:00:00\x01269=4\x01270=123\x01269=7\x01270=123\x01269=8\x01270=123\x01269=5\x01270=123\x01269=B\x01270=1\x01269=v\x01270=1.23\x01269=s\x01272=20181026\x01273=00:00:00\x01269=4\x01270=1350\x01269=7\x01270=1450\x01269=8\x01270=1100\x01269=5\x01270=1100\x01269=B\x01270=550\x01269=v\x01270=7125\x01269=s\x01272=20181029\x01273=00:00:00\x01269=4\x01270=1000\x01269=7\x01270=1000\x01269=8\x01270=1000\x01269=5\x01270=1000\x01269=B\x01270=400\x01269=v\x01270=4000\x01269=s\x01272=20181030\x01273=00:00:00\x01269=4\x01270=-2147483648\x01269=7\x01270=-2147483648\x01269=8\x01270=-2147483648\x01269=5\x01270=-2147483648\x01269=B\x01270=0\x01269=v\x01270=0\x01269=s\x01272=20181031\x01273=00:00:00\x01269=4\x01270=1030\x01269=7\x01270=1070\x01269=8\x01270=1030\x01269=5\x01270=1050\x01269=B\x01270=580\x01269=v\x01270=6070\x01269=s\x01272=20181101\x01273=00:00:00\x01269=4\x01270=1040\x01269=7\x01270=1040\x01269=8\x01270=1040\x01269=5\x01270=1040\x01269=B\x01270=200\x01269=v\x01270=2080\x01269=s\x01272=20181102\x01273=00:00:00\x01269=4\x01270=-2147483648\x01269=7\x01270=-2147483648\x01269=8\x01270=-2147483648\x01269=5\x01270=-2147483648\x01269=B\x01270=0\x01269=v\x01270=0\x01269=s\x01272=20181105\x01273=00:00:00\x01269=4\x01270=-2147483648\x01269=7\x01270=-2147483648\x01269=8\x01270=-2147483648\x01269=5\x01270=-2147483648\x01269=B\x01270=0\x01269=v\x01270=0\x01269=s\x01272=20181106\x01273=00:00:00\x01269=4\x01270=-2147483648\x01269=7\x01270=-2147483648\x01269=8\x01270=-2147483648\x01269=5\x01270=-2147483648\x01269=B\x01270=0\x01269=v\x01270=0\x01269=s\x01272=20181107\x01273=00:00:00\x01269=4\x01270=-2147483648\x01269=7\x01270=-2147483648\x01269=8\x01270=-2147483648\x01269=5\x01270=-2147483648\x01269=B\x01270=0\x01269=v\x01270=0\x01269=s\x01272=20181108\x01273=00:00:00\x01269=4\x01270=-2147483648\x01269=7\x01270=-2147483648\x01269=8\x01270=-2147483648\x01269=5\x01270=-2147483648\x01269=B\x01270=0\x01269=v\x01270=0\x01269=s\x01272=20181109\x01273=00:00:00\x01269=4\x01270=1105\x01269=7\x01270=1105\x01269=8\x01270=1105\x01269=5\x01270=1105\x01269=B\x01270=50\x01269=v\x01270=552.5\x01269=s\x01272=20181112\x01273=00:00:00\x01269=4\x01270=1100\x01269=7\x01270=1100\x01269=8\x01270=1100\x01269=5\x01270=1100\x01269=B\x01270=100\x01269=v\x01270=1100\x01269=s\x01272=20181123\x01273=00:00:00\x01269=4\x01270=1100\x01269=7\x01270=1100\x01269=8\x01270=1100\x01269=5\x01270=1100\x01269=B\x01270=2611\x01269=v\x01270=28721\x01269=s\x01272=20181126\x01273=00:00:00\x01269=4\x01270=1100\x01269=7\x01270=1100\x01269=8\x01270=1100\x01269=5\x01270=1100\x01269=B\x01270=4367\x01269=v\x01270=48037\x01269=s\x01272=20181128\x01273=00:00:00\x01269=4\x01270=950\x01269=7\x01270=10000\x01269=8\x01270=639\x01269=5\x01270=639\x01269=B\x01270=3710\x01269=v\x01270=351652.9\x01269=s\x01272=20181203\x01273=00:00:00\x01269=4\x01270=639\x01269=7\x01270=639\x01269=8\x01270=639\x01269=5\x01270=639\x01269=B\x01270=150\x01269=v\x01270=0\x01269=s\x01272=20181205\x01273=00:00:00\x01269=4\x01270=700\x01269=7\x01270=1600\x01269=8\x01270=50\x01269=5\x01270=1200\x01269=B\x01270=76150\x01269=v\x01270=555550\x01269=s\x01272=20181210\x01273=00:00:00\x01269=4\x01270=1500\x01269=7\x01270=1500\x01269=8\x01270=1200\x01269=5\x01270=1200\x01269=B\x01270=1520\x01269=v\x01270=21834\x01269=s\x01272=20181211\x01273=00:00:00\x019960=1\x019961=1\x0110046=100\x0110=246\x01"  # noqa


@pytest.fixture
@pytest.mark.asyncio
async def sample_w_historical_msg(
    decoder_app, msg_parser_app, sample_raw_w_historical_msg
):
    """
    :return: A parsed MarketDataSnapshotFullRefresh (W) FIX message, based on sample received from 4AX staging server
    """
    await msg_parser_app.initialize()

    rm = await decoder_app.on_receive(
        sample_raw_w_historical_msg
    )  # Pre-process message as would be the case in normal pipeline

    return await msg_parser_app.on_receive(rm)


@pytest.fixture
def w_historical_msg():
    """
    Market Data Snapshot message (MsgType "W")
    """
    market_data_snapshot_message = generic_message_factory(
        (connection.protocol.Tag.SecurityID, "1000000001"),
        (connection.protocol.Tag.MDReqID, 0),
        (connection.protocol.Tag.SubscriptionRequestType, "h"),
        (connection.protocol.Tag.NoMDEntryTypes, 1),
        (connection.protocol.Tag.MDEntryType, 2),
        (9960, 1),
        (9961, 1),
        (10046, 100),
    )

    market_data_snapshot_message.NoMDEntries = Group(
        (connection.protocol.Tag.NoMDEntries, 14),
        # Dec 1st, 2018 data:
        (connection.protocol.Tag.MDEntryType, "4"),  # Opening price
        (connection.protocol.Tag.MDEntryPx, "5"),
        (connection.protocol.Tag.MDEntryType, "5"),  # Closing price
        (connection.protocol.Tag.MDEntryPx, "10"),
        (connection.protocol.Tag.MDEntryType, "7"),  # Trading session high price
        (connection.protocol.Tag.MDEntryPx, "15"),
        (connection.protocol.Tag.MDEntryType, "8"),  # Trading session low price
        (connection.protocol.Tag.MDEntryPx, "12"),
        (connection.protocol.Tag.MDEntryType, "B"),  # Total traded volume
        (connection.protocol.Tag.MDEntryPx, "100"),
        (connection.protocol.Tag.MDEntryType, "v"),  # Trade value
        (connection.protocol.Tag.MDEntryPx, "1000"),
        (connection.protocol.Tag.MDEntryType, "s"),  # Date?
        (connection.protocol.Tag.MDEntryDate, "20181201"),
        (connection.protocol.Tag.MDEntryTime, "00:00:00"),
        # Dec 2nd, 2018 data:
        (connection.protocol.Tag.MDEntryType, "4"),  # Opening price
        (connection.protocol.Tag.MDEntryPx, "6"),
        (connection.protocol.Tag.MDEntryType, "5"),  # Closing price
        (connection.protocol.Tag.MDEntryPx, "11"),
        (connection.protocol.Tag.MDEntryType, "7"),  # Trading session high price
        (connection.protocol.Tag.MDEntryPx, "16"),
        (connection.protocol.Tag.MDEntryType, "8"),  # Trading session low price
        (connection.protocol.Tag.MDEntryPx, "13"),
        (connection.protocol.Tag.MDEntryType, "B"),  # Total traded volume
        (connection.protocol.Tag.MDEntryPx, "101"),
        (connection.protocol.Tag.MDEntryType, "v"),  # Trade value
        (connection.protocol.Tag.MDEntryPx, "1001"),
        (connection.protocol.Tag.MDEntryType, "s"),  # Date?
        (connection.protocol.Tag.MDEntryDate, "20181202"),
        (connection.protocol.Tag.MDEntryTime, "00:00:00"),
        template=[
            connection.protocol.Tag.MDEntryType,
            connection.protocol.Tag.MDEntryPx,
            connection.protocol.Tag.MDEntrySize,
            connection.protocol.Tag.MDEntryDate,
            connection.protocol.Tag.MDEntryTime,
            connection.protocol.Tag.MDUpdateAction,
            connection.protocol.Tag.OpenCloseSettlFlag,
            connection.protocol.Tag.NumberOfOrders,
            connection.protocol.Tag.MDEntryPositionNo,
        ],
    )

    return market_data_snapshot_message


@pytest.fixture
def sample_raw_w_snapshot_msg():
    """
    :return: Actual MarketDataSnapshotFullRefresh snapshot (W) FIX message received from 4AX staging server
    """
    return b"8=FIX.4.4\x019=546\x0135=W\x0134=14\x0149=market_data\x0152=20190103-13:47:35.811\x0156=ATRADE\x0148=1000000160\x0155=4AASP\x01262=a3525c81408a40518f6ba23239de0482\x01268=10\x01269=0\x01270=-2147483648\x01271=0\x01346=0\x01290=0\x01269=1\x01270=-2147483648\x01271=0\x01346=0\x01290=0\x01269=0\x01270=-2147483648\x01271=0\x01346=0\x01290=1\x01269=1\x01270=-2147483648\x01271=0\x01346=0\x01290=1\x01269=0\x01270=-2147483648\x01271=0\x01346=0\x01290=2\x01269=1\x01270=-2147483648\x01271=0\x01346=0\x01290=2\x01269=0\x01270=-2147483648\x01271=0\x01346=0\x01290=3\x01269=1\x01270=-2147483648\x01271=0\x01346=0\x01290=3\x01269=0\x01270=-2147483648\x01271=0\x01346=0\x01290=4\x01269=1\x01270=-2147483648\x01271=0\x01346=0\x01290=4\x0110046=100\x0110216=0\x0110=234\x01"  # noqa


@pytest.fixture
@pytest.mark.asyncio
async def sample_w_snapshot_msg(decoder_app, msg_parser_app, sample_raw_w_snapshot_msg):
    """
    :return: A parsed MarketDataSnapshotFullRefresh (W) FIX message, based on sample received from 4AX staging server
    """
    await msg_parser_app.initialize()

    rm = await decoder_app.on_receive(
        sample_raw_w_snapshot_msg
    )  # Pre-process message as would be the case in normal pipeline

    return await msg_parser_app.on_receive(rm)


@pytest.fixture
def w_snapshot_msg():
    """
    Market Data Snapshot message (MsgType "W")
    """
    market_data_snapshot_message = generic_message_factory(
        (connection.protocol.Tag.SecurityID, "1000000001"),
        (connection.protocol.Tag.MDReqID, 0),
        (10046, 100),
        (10216, 0),
    )

    market_data_snapshot_message.NoMDEntries = Group(
        (connection.protocol.Tag.NoMDEntries, 10),
        # Leading bid
        (connection.protocol.Tag.MDEntryType, "0"),  # Bid
        (connection.protocol.Tag.MDEntryPx, "10"),  # Price
        (connection.protocol.Tag.MDEntrySize, "10"),  # Size
        (connection.protocol.Tag.NumberOfOrders, "2"),  # No. of individual orders
        (connection.protocol.Tag.MDEntryPositionNo, 0),  # Position
        # 2nd bid
        (connection.protocol.Tag.MDEntryType, "0"),  # Bid
        (connection.protocol.Tag.MDEntryPx, "8"),  # Price
        (connection.protocol.Tag.MDEntrySize, "100"),  # Size
        (connection.protocol.Tag.NumberOfOrders, "1"),  # No. of individual orders
        (connection.protocol.Tag.MDEntryPositionNo, 1),  # Position
        # 3rd bid
        (connection.protocol.Tag.MDEntryType, "0"),  # Bid
        (connection.protocol.Tag.MDEntryPx, "7"),  # Price
        (connection.protocol.Tag.MDEntrySize, "1000"),  # Size
        (connection.protocol.Tag.NumberOfOrders, "50"),  # No. of individual orders
        (connection.protocol.Tag.MDEntryPositionNo, 2),  # Position
        # 4th bid - empty
        (connection.protocol.Tag.MDEntryType, "0"),  # Bid
        (connection.protocol.Tag.MDEntryPx, utils.null),  # Price
        (connection.protocol.Tag.MDEntrySize, "0"),  # Size
        (connection.protocol.Tag.NumberOfOrders, "0"),  # No. of individual orders
        (connection.protocol.Tag.MDEntryPositionNo, 3),  # Position
        # 5th bid - empty
        (connection.protocol.Tag.MDEntryType, "0"),  # Bid
        (connection.protocol.Tag.MDEntryPx, utils.null),  # Price
        (connection.protocol.Tag.MDEntrySize, "0"),  # Size
        (connection.protocol.Tag.NumberOfOrders, "0"),  # No. of individual orders
        (connection.protocol.Tag.MDEntryPositionNo, 4),  # Position
        # Leading offer
        (connection.protocol.Tag.MDEntryType, "1"),  # Offer
        (connection.protocol.Tag.MDEntryPx, "11"),  # Price
        (connection.protocol.Tag.MDEntrySize, "1000"),  # Size
        (connection.protocol.Tag.NumberOfOrders, "25"),  # No. of individual orders
        (connection.protocol.Tag.MDEntryPositionNo, 0),  # Position
        # 2nd offer - empty
        (connection.protocol.Tag.MDEntryType, "1"),  # Offer
        (connection.protocol.Tag.MDEntryPx, utils.null),  # Price
        (connection.protocol.Tag.MDEntrySize, "0"),  # Size
        (connection.protocol.Tag.NumberOfOrders, "0"),  # No. of individual orders
        (connection.protocol.Tag.MDEntryPositionNo, 1),  # Position
        # 3rd offer - empty
        (connection.protocol.Tag.MDEntryType, "1"),  # Offer
        (connection.protocol.Tag.MDEntryPx, utils.null),  # Price
        (connection.protocol.Tag.MDEntrySize, "0"),  # Size
        (connection.protocol.Tag.NumberOfOrders, "0"),  # No. of individual orders
        (connection.protocol.Tag.MDEntryPositionNo, 2),  # Position
        # 4th offer - empty
        (connection.protocol.Tag.MDEntryType, "1"),  # Offer
        (connection.protocol.Tag.MDEntryPx, utils.null),  # Price
        (connection.protocol.Tag.MDEntrySize, "0"),  # Size
        (connection.protocol.Tag.NumberOfOrders, "0"),  # No. of individual orders
        (connection.protocol.Tag.MDEntryPositionNo, 3),  # Position
        # 5th offer - empty
        (connection.protocol.Tag.MDEntryType, "1"),  # Offer
        (connection.protocol.Tag.MDEntryPx, utils.null),  # Price
        (connection.protocol.Tag.MDEntrySize, "0"),  # Size
        (connection.protocol.Tag.NumberOfOrders, "0"),  # No. of individual orders
        (connection.protocol.Tag.MDEntryPositionNo, 4),  # Position
        template=[
            connection.protocol.Tag.MDEntryType,
            connection.protocol.Tag.MDEntryPx,
            connection.protocol.Tag.MDEntrySize,
            connection.protocol.Tag.MDEntryDate,
            connection.protocol.Tag.MDEntryTime,
            connection.protocol.Tag.MDUpdateAction,
            connection.protocol.Tag.OpenCloseSettlFlag,
            connection.protocol.Tag.NumberOfOrders,
            connection.protocol.Tag.MDEntryPositionNo,
        ],
    )

    return market_data_snapshot_message


@pytest.fixture
def sample_raw_f_msg():
    """
    :return: Actual SecurityStatus snapshot (f) FIX message received from 4AX staging server
    """
    return b"8=FIX.4.4\x019=122\x0135=f\x0134=15\x0149=market_data\x0152=20190103-14:11:02.600\x0156=ATRADE\x0148=1000000160\x0155=4AASP\x0160=20190103-14:11:02.600\x01325=Y\x01326=26\x0110=080\x01"  # noqa


@pytest.fixture
@pytest.mark.asyncio
async def sample_f_msg(decoder_app, msg_parser_app, sample_raw_f_msg):
    """
    :return: A parsed SecurityStatus snapshot (f) FIX message, based on sample received from 4AX staging server
    """
    await msg_parser_app.initialize()

    rm = await decoder_app.on_receive(
        sample_raw_f_msg
    )  # Pre-process message as would be the case in normal pipeline

    return await msg_parser_app.on_receive(rm)


@pytest.fixture
def execution_report_status_msg():
    """
    ExecutionReport message (MsgType "8"), status update (ExecType "I")
    """
    execution_report_msg = generic_message_factory(
        (
            connection.protocol.Tag.MsgType,
            connection.protocol.MsgType.ExecutionReport,
        ),
        (connection.protocol.Tag.Account, 76),
        (connection.protocol.Tag.AvgPx, 8.02546816),
        # (connection.protocol.Tag.ClOrdID, ""),
        # (connection.protocol.Tag.OrigClOrdID, ""),
        (connection.protocol.Tag.CumQty, 1068),
        (connection.protocol.Tag.ExecID, "32075"),
        (connection.protocol.Tag.LastPx, 800),
        (connection.protocol.Tag.LastQty, 463),
        (connection.protocol.Tag.OrderID, 5187),
        (connection.protocol.Tag.OrderQty, 1068),
        (connection.protocol.Tag.OrdStatus, 2),
        (connection.protocol.Tag.OrdType, 2),
        (connection.protocol.Tag.Price, 800),
        (connection.protocol.Tag.SecurityID, "1000000001"),
        (connection.protocol.Tag.Side, 2),
        (connection.protocol.Tag.Symbol, "TEST"),
        (connection.protocol.Tag.TimeInForce, "6"),
        (connection.protocol.Tag.TransactTime, "20210125-07:07:45.275"),
        (connection.protocol.Tag.ExDestination, "4AX"),
        (connection.protocol.Tag.ExecType, "I"),
        (connection.protocol.Tag.LeavesQty, 0),
        (connection.protocol.Tag.SecurityType, "CS"),
        (connection.protocol.Tag.MassStatusReqID, "20229202a50b422ebedc3a3016e91069"),
        (connection.protocol.Tag.LastRptRequested, "N"),
        (connection.protocol.Tag.StartDate, "20210120-07:00:39.678"),
        (connection.protocol.Tag.TradeReportID, "123"),
        (
            10037,
            "5;S;12;0;1;0;1611126039;1068;1068;800;;0;1;0;1783424|12;1;3;1;1611126039;1068;1068;800;29;0;0;1813929;1821951|11;2;4;2;1611126039;524;544;805;11954;0;1831620;1833928|11;2;5;2;1611126039;463;61;800;11956;0;1855803;1857353|9;16;6;2;1611126039;463;;1;0;2681136|9;16;7;2;1611126039;463;;1;0;3065342|11;3;1;3;1611558465;0;463;800;11994;0;-2147483648;513689065|9;16;2;3;1611558465;0;;1;-2147483648;514055188||",  # noqa: E501
        ),  # noqa
        (10211, 1114838),
        (10253, "ATR"),
    )

    return execution_report_msg


@pytest.fixture
def sample_raw_8_status_msg():
    """
    :return: Actual ExecutionReport (8) ExecType (I) 'status' FIX message received from 4AX staging server
    """
    return b"8=FIX.4.4\x019=799\x0135=8\x0134=3756\x0149=order_router\x0152=20210503-11:46:54.636\x0156=ATRADE\x011=76\x016=8.02546816\x0111=PExVn9npPPUHkgFadfUDBJ\x0114=1068\x0117=3768\x0131=800\x0132=463\x0137=5187\x0138=1068\x0139=2\x0140=2\x0144=800\x0148=1000000160\x0154=2\x0155=4AASP\x0159=6\x0160=20210125-07:07:45.275\x01100=4AX\x01150=I\x01151=0\x01167=CS\x01168=20210125-22:00:00\x01211=0\x01432=20210126\x01584=236ccc62f2744f68a274d879f0a552cc\x01912=N\x01916=20210120-07:00:39.678\x0110037=5;S;12;0;1;0;1611126039;1068;1068;800;;0;1;0;1783424|12;1;3;1;1611126039;1068;1068;800;29;0;0;1813929;1821951|11;2;4;2;1611126039;524;544;805;11954;0;1831620;1833928|11;2;5;2;1611126039;463;61;800;11956;0;1855803;1857353|9;16;6;2;1611126039;463;;1;0;2681136|9;16;7;2;1611126039;463;;1;0;3065342|11;3;1;3;1611558465;0;463;800;11994;0;-2147483648;513689065|9;16;2;3;1611558465;0;;1;-2147483648;514055188|\x0110211=1114838\x0110253=ATR\x0110=179\x01"  # noqa


@pytest.fixture
@pytest.mark.asyncio
async def sample_8_status_msg(
    order_management_decoder_app,
    order_management_msg_parser_app,
    sample_raw_8_status_msg,
):
    """
    :return: A parsed ExecutionReport (8) ExecType (I) 'status' FIX message, based on sample received from 4AX staging
    server
    """
    await order_management_msg_parser_app.initialize()

    rm = await order_management_decoder_app.on_receive(
        sample_raw_8_status_msg
    )  # Pre-process message as would be the case in normal pipeline

    return await order_management_msg_parser_app.on_receive(rm)


@pytest.fixture
def sample_raw_8_cleared_msg_seq():
    """
    :return: Actual ExecutionReport (8) ExecType (c) 'cleared' FIX message sequence received from 4AX staging server
    """
    return [
        b"8=FIX.4.4\x019=383\x0135=8\x0134=10410\x0149=order_router\x0152=20210503-11:54:41.544\x0156=ATRADE\x011=76\x016=8.05\x0111=PExVn9npPPUHkgFadfUDBJ\x0114=605\x0117=11953:11954\x0131=805\x0132=544\x0137=5187\x0139=1\x0144=800\x0148=1000000160\x0154=2\x0155=4AASP\x0160=20210120-07:00:39.865\x01100=4AX\x01136=4\x01137=35.03\x01139=4\x01137=26.27\x01139=A\x01137=9.25\x01139=E\x01137=0.43\x01139=C\x01150=c\x01151=463\x01571=11954\x01584=67d3d4078f4e4458a91e32a2321ed099\x01912=N\x0110036=256\x0110086=2\x0110253=ATR\x0110=136\x01",  # noqa
        b"8=FIX.4.4\x019=385\x0135=8\x0134=10411\x0149=order_router\x0152=20210503-11:54:41.544\x0156=ATRADE\x011=76\x016=8.04495868\x0111=PExVn9npPPUHkgFadfUDBJ\x0114=605\x0117=11955:11956\x0131=800\x0132=61\x0137=5187\x0139=1\x0144=800\x0148=1000000160\x0154=2\x0155=4AASP\x0160=20210120-07:00:39.865\x01100=4AX\x01136=4\x01137=3.9\x01139=4\x01137=2.92\x01139=A\x01137=1.02\x01139=E\x01137=0.04\x01139=C\x01150=c\x01151=463\x01571=11956\x01584=67d3d4078f4e4458a91e32a2321ed099\x01912=N\x0110036=256\x0110086=2\x0110253=ATR\x0110=250\x01",  # noqa
        b"8=FIX.4.4\x019=390\x0135=8\x0134=10415\x0149=order_router\x0152=20210503-11:54:41.545\x0156=ATRADE\x011=76\x016=8.02546816\x0111=PExVn9npPPUHkgFadfUDBJ\x0114=1068\x0117=11995:11994\x0131=800\x0132=463\x0137=5187\x0139=2\x0144=800\x0148=1000000160\x0154=2\x0155=4AASP\x0160=20210125-07:07:45.275\x01100=4AX\x01136=4\x01137=29.63\x01139=4\x01137=22.22\x01139=A\x01137=7.83\x01139=E\x01137=0.37\x01139=C\x01150=c\x01151=0\x01571=11994\x01584=67d3d4078f4e4458a91e32a2321ed099\x01912=N\x0110036=16640\x0110086=2\x0110253=ATR\x0110=5\x01",  # noqa
    ]


@pytest.fixture
@pytest.mark.asyncio
async def sample_8_cleared_msg_seq(
    order_management_decoder_app,
    order_management_msg_parser_app,
    sample_raw_8_cleared_msg_seq,
):
    """
    :return: A parsed sequence of ExecutionReport (8) ExecType (c) 'cleared' FIX messages received from 4AX staging
    server
    """
    messages = []

    await order_management_msg_parser_app.initialize()

    for msg in sample_raw_8_cleared_msg_seq:
        rm = await order_management_decoder_app.on_receive(
            msg
        )  # Pre-process message as would be the case in normal pipeline

        messages.append(await order_management_msg_parser_app.on_receive(rm))

    return messages
