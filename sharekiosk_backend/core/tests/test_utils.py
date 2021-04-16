from _socket import timeout
from datetime import datetime
from decimal import Decimal
from unittest import mock

from django.utils import timezone

from sharekiosk_backend.clients.tests.factories import IndividualClientFactory
from .. import utils


def test_can_connect():
    with mock.patch(
        "sharekiosk_backend.core.utils.socket.socket.connect", return_value=None
    ):
        assert utils.can_connect("localhost", 80) == (True, None)


def test_can_connect_fail():
    with mock.patch(
        "sharekiosk_backend.core.utils.socket.socket.connect",
        side_effect=ConnectionRefusedError("some reason"),
    ):
        result, exception = utils.can_connect("localhost", 80)
        assert result is False
        assert type(exception) is ConnectionRefusedError


def test_can_connect_timeout():
    with mock.patch(
        "sharekiosk_backend.core.utils.socket.socket.connect",
        side_effect=timeout("timedout"),
    ):
        result, exception = utils.can_connect("localhost", 80)
        assert result is False
        assert type(exception) is timeout


def test_render_value_number():
    assert utils.render_value(1000, decimals=0) == "1,000"
    assert utils.render_value(10000, decimals=0) == "10,000"
    assert utils.render_value(10000.000000, decimals=0) == "10,000"

    assert utils.render_value(Decimal(10000.00000), decimals=0) == "10,000"


def test_render_value_amount():
    assert utils.render_value(1000) == "1,000.00"
    assert utils.render_value(10000) == "10,000.00"
    assert utils.render_value(10000.125000) == "10,000.12"

    assert utils.render_value(Decimal(10000.00000)) == "10,000.00"


# Assumes market hours is 9:00 to 16:00
def test_delay_to_market_hours_intra_day():
    with mock.patch("sharekiosk_backend.core.utils.timezone") as mock_date:

        mock_date.localtime.return_value = datetime(
            2018, 10, 18, 9, 0, 0, 0
        )  # 9am on a Thursday
        mock_date.side_effect = lambda *args, **kw: timezone.now(*args, **kw)
        assert utils.delay_to_market_hours() == 0


# Assumes market hours is 9:00 to 16:00
def test_delay_to_market_hours_weekend():
    with mock.patch("sharekiosk_backend.core.utils.timezone") as mock_date:

        mock_date.side_effect = lambda *args, **kw: timezone.now(*args, **kw)

        market_open_monday = datetime(
            2018, 10, 22, 9, 00, 0, 0
        )  # Market opens 9:00 on Monday morning

        for calendar_day in [20, 21]:  # Saturday and Sunday
            reference_date = datetime(2018, 10, calendar_day, 6, 0, 0, 0)  # 6am
            mock_date.localtime.return_value = reference_date

            wait_until = datetime.fromtimestamp(
                reference_date.timestamp() + utils.delay_to_market_hours() / 1_000
            )

            assert wait_until == market_open_monday

            reference_date = datetime(2018, 10, calendar_day, 9, 1, 0, 0)  # 9:01am
            mock_date.localtime.return_value = reference_date

            wait_until = datetime.fromtimestamp(
                reference_date.timestamp() + utils.delay_to_market_hours() / 1_000
            )

            assert wait_until == market_open_monday

            reference_date = datetime(2018, 10, calendar_day, 21, 1, 0, 0)  # 9:01pm
            mock_date.localtime.return_value = reference_date

            wait_until = datetime.fromtimestamp(
                reference_date.timestamp() + utils.delay_to_market_hours() / 1_000
            )

            assert wait_until == market_open_monday


# Assumes market hours is 9:00 to 16:00
def test_delay_to_market_hours_public_holiday(christmas_public_holiday):
    with mock.patch("sharekiosk_backend.core.utils.timezone") as mock_date:

        start_date = datetime(2019, 12, 25, 9, 0, 0, 0)  # 9am on Christmas

        mock_date.side_effect = lambda *args, **kw: timezone.now(*args, **kw)
        mock_date.localtime.return_value = start_date

        wait_until = datetime.fromtimestamp(
            start_date.timestamp() + utils.delay_to_market_hours() / 1_000
        )

        expected_end_date = datetime(2019, 12, 26, 9, 0, 0, 0)  # 9am on Boxing Day

        assert wait_until == expected_end_date


def test_delay_to_market_hours_public_holiday_regression_228(
    long_weekend_public_holidays,
):
    # https://github.com/a-trade-brokerage/sharekiosk_backend/issues/228
    with mock.patch("sharekiosk_backend.core.utils.timezone") as mock_date:

        start_date = datetime(2019, 12, 26, 21, 0, 0, 0)

        mock_date.side_effect = lambda *args, **kw: timezone.now(*args, **kw)
        mock_date.localtime.return_value = start_date

        wait_until = datetime.fromtimestamp(
            start_date.timestamp() + utils.delay_to_market_hours() / 1_000
        )

        expected_end_date = datetime(2019, 12, 31, 9, 0, 0, 0)

        assert wait_until == expected_end_date


# Assumes market hours is 9:00 to 16:00
def test_delay_to_market_hours_long_weekend(long_weekend_public_holidays):
    with mock.patch("sharekiosk_backend.core.utils.timezone") as mock_date:
        start_date = datetime(
            2019, 12, 27, 9, 0, 0, 0
        )  # 9am on the first day of the long weekend (Friday 27 December)

        mock_date.side_effect = lambda *args, **kw: timezone.now(*args, **kw)
        mock_date.localtime.return_value = start_date

        wait_until = datetime.fromtimestamp(
            start_date.timestamp() + utils.delay_to_market_hours() / 1_000
        )

        expected_end_date = datetime(
            2019, 12, 31, 9, 0, 0, 0
        )  # 9am on the last day of the long weekend (Monday 31 December)

        assert wait_until == expected_end_date


# Assumes market hours is 9:00 to 16:00
def test_delay_to_market_hours_too_early():
    with mock.patch("sharekiosk_backend.core.utils.timezone") as mock_date:

        mock_date.side_effect = lambda *args, **kw: timezone.now(*args, **kw)

        reference_date = datetime(2018, 10, 18, 6, 0, 0, 0)  # 6am on a Thursday
        mock_date.localtime.return_value = reference_date

        wait_until = datetime.fromtimestamp(
            reference_date.timestamp() + utils.delay_to_market_hours() / 1_000
        )

        assert wait_until == datetime(2018, 10, 18, 9, 0, 0, 0)

        # Too early due to offset
        reference_date = datetime(2018, 10, 18, 9, 30, 0, 0)  # 9:30am on a Thursday
        mock_date.localtime.return_value = reference_date

        earliest_date = datetime.fromtimestamp(
            reference_date.timestamp()
            + utils.delay_to_market_hours(
                market_open_offset=+1000 * 60 * 45,  # 45 mins after market opens
                market_close_offset=0,
            )
            / 1_000
        )

        assert earliest_date == datetime(2018, 10, 18, 9, 45, 0, 0)


# Assumes market hours is 9:00 to 16:00
def test_delay_to_market_hours_too_late():
    with mock.patch("sharekiosk_backend.core.utils.timezone") as mock_date:

        mock_date.side_effect = lambda *args, **kw: timezone.now(*args, **kw)
        reference_date = timezone.datetime(
            2018, 10, 18, 18, 0, 0, 0
        )  # 6pm on a Thursday
        mock_date.localtime.return_value = reference_date

        wait_until = datetime.fromtimestamp(
            reference_date.timestamp() + utils.delay_to_market_hours() / 1_000
        )

        assert wait_until == datetime(
            2018, 10, 19, 9, 0, 0, 0
        )  # Market open on the next day

        # Too late due to offset
        reference_date = datetime(2018, 10, 18, 15, 30, 0, 0)  # 3:30pm on a Thursday
        mock_date.localtime.return_value = reference_date

        earliest_date = datetime.fromtimestamp(
            reference_date.timestamp()
            + utils.delay_to_market_hours(
                market_open_offset=0,
                market_close_offset=-1000 * 60 * 45,  # 45 mins before market closes,
            )
            / 1_000
        )

        assert earliest_date == datetime(
            2018, 10, 19, 9, 0, 0, 0
        )  # Market open on the next day


def test_delay_to_registry_available_intra_day():
    with mock.patch("sharekiosk_backend.core.utils.timezone") as mock_date:

        mock_date.localtime.return_value = datetime(
            2018, 10, 18, 16, 15, 0, 0
        )  # 16:55 on a Thursday
        mock_date.side_effect = lambda *args, **kw: timezone.now(*args, **kw)
        assert utils.delay_to_registry_available() == 0


def test_delay_to_registry_available_too_early():
    with mock.patch("sharekiosk_backend.core.utils.timezone") as mock_date:

        mock_date.side_effect = lambda *args, **kw: timezone.now(*args, **kw)

        reference_date = datetime(2018, 10, 18, 7, 0, 0, 0)  # 7am on a Thursday
        mock_date.localtime.return_value = reference_date

        wait_until = datetime.fromtimestamp(
            reference_date.timestamp() + utils.delay_to_registry_available() / 1_000
        )

        assert wait_until == datetime(
            2018, 10, 18, 7, 5, 0, 0
        )  # Wait until registry available @ 7:05


def test_delay_to_registry_available_too_late():
    with mock.patch("sharekiosk_backend.core.utils.timezone") as mock_date:

        mock_date.side_effect = lambda *args, **kw: timezone.now(*args, **kw)
        reference_date = timezone.datetime(
            2018, 10, 18, 17, 0, 0, 0
        )  # 5pm on a Thursday
        mock_date.localtime.return_value = reference_date

        wait_until = datetime.fromtimestamp(
            reference_date.timestamp() + utils.delay_to_registry_available() / 1_000
        )

        assert wait_until == datetime(
            2018, 10, 19, 7, 5, 0, 0
        )  # Registry available @ 7:05 next day


def test_is_registry_available_returns_false_prior_to_7_05am():
    with mock.patch("sharekiosk_backend.core.utils.timezone") as mock_date:

        mock_date.localtime.return_value = datetime(
            2018, 10, 18, 7, 4, 59, 0
        )  # Just before 7:04:59 on a Thursday
        mock_date.side_effect = lambda *args, **kw: timezone.now(*args, **kw)
        assert not utils.is_registry_available(0, None)


def test_is_registry_available_returns_true_between_7_05am_and_4_55pm():
    with mock.patch("sharekiosk_backend.core.utils.timezone") as mock_date:

        mock_date.localtime.return_value = datetime(
            2018, 10, 18, 7, 5, 0, 0
        )  # 7am on a Thursday
        mock_date.side_effect = lambda *args, **kw: timezone.now(*args, **kw)
        assert utils.is_registry_available(0, None)

        mock_date.localtime.return_value = datetime(
            2018, 10, 18, 16, 55, 0, 0
        )  # 4:55pm on a Thursday
        mock_date.side_effect = lambda *args, **kw: timezone.now(*args, **kw)
        assert utils.is_registry_available(0, None)


def test_is_registry_available_returns_false_after_4_55pm():
    with mock.patch("sharekiosk_backend.core.utils.timezone") as mock_date:

        mock_date.localtime.return_value = datetime(
            2018, 10, 18, 16, 55, 1, 0
        )  # After 4:55pm on a Thursday
        mock_date.side_effect = lambda *args, **kw: timezone.now(*args, **kw)
        assert not utils.is_registry_available(0, None)


def test_get_foreign_fields():
    instance = IndividualClientFactory.create()
    foreign_fields = utils.get_foreign_fields(instance)

    assert len(foreign_fields) == 7


def test_get_latest_modified_time():
    proto_client = IndividualClientFactory.create()

    contact = proto_client.juristic_person.contact
    contact.cell_phone = "+27 83 123 4566"
    contact.save()

    proto_client.refresh_from_db()

    assert utils.get_latest_modified_time(proto_client) == contact.modified


def test_rec_merge():
    d1 = {1: {"a": "A"}, 2: {"b": "B"}}
    d2 = {2: {"b": "C"}, 3: {"d": "D"}}

    assert utils.rec_merge(d1, d2) == {1: {"a": "A"}, 2: {"b": "C"}, 3: {"d": "D"}}


def test_get_duplicate_keys():
    d = {"key_a": {"key_a_a": "A"}, "key_b": {"key_b": "B"}}

    assert utils.get_duplicate_keys(d) == {"key_b"}


def test_round_decimal_rounds_down_to_two_decimal_places_by_default():
    assert str(utils.round_decimal(Decimal(12.3456), 0)) == "12"
    assert str(utils.round_decimal(Decimal(12.3456), 1)) == "12.3"
    assert str(utils.round_decimal(Decimal(12.3456), 2)) == "12.34"
    assert str(utils.round_decimal(Decimal(12.3456), 3)) == "12.345"
