import collections
from collections import namedtuple
from datetime import datetime

from django.utils.translation import ugettext_lazy as _
import reprlib

from wtfix.core.exceptions import ParsingError


def date_from_fix_value(value):
    # 4AX stores dates in YYYYMMDD format
    return datetime.strptime(value, "%Y%m%d")


def datetime_from_fix_value(value):
    # 4AX stores datetime in YYYYMMDD-HH:MM:SS.uuu format
    time_components = value.rsplit(".")  # Get micro seconds
    micro = time_components[-1].ljust(6, "0")  # Right fill with up to 6 zeros

    return datetime.strptime(
        f"{time_components[0]}.{micro} +0000", "%Y%m%d-%H:%M:%S.%f %z"
    )


# TODO: Remove this class if we do not get version 5 of the spec for tag 10037.
class OrderHistory(collections.abc.Iterator):
    """
    Parser for Argo custom tag 10037

    Order history Snapshot:

    10037=4;S;10;1;0;1323899370;1;20000000;;0;1;0;5372|6;3;1;1323899370;0;19238;27380|

    Order history incremental update:

    10037=4;I;6;5;10;1323755218;0;210218213;210221557|

    VERSION_INFO 4
    SNAPSHOT/INCREMENTAL_FLAG S or I
    SERIALIZED_ORDER_HISTORY_ENTRY is a set of fields delimited with ';';
    """

    BASE_FIELDS = [
        "update_count",  # Sequenced Order History Update count
        "order_state",  # Order State (see OrderState enum)
        "timestamp",  # UTC timestamp of Order's Last update time
        "qty",  # Fill Qty
        "price",  # Fill Price
        "exec_id",  # ExecutionID (TradeID for fill/partial fill)
    ]
    HR_TIME = [
        "time_source",  # noqa 0/1 (0 - HRTime of FIX message from Client to Exchange , 1 - HRTime of Fix message from Exchnage to Client)
        "time_1",  # Time (in 100nanoseconds) between OrderInit and Fix Message receiving (FIX from client or exchange)
        "time_2",  # Time (in 100nanoseconds) between OrderInit and Fix Message processing (Order Latency)
    ]

    Fill = namedtuple(
        "Fill", BASE_FIELDS + HR_TIME
    )  # "9;%d;%d;%d;%d;%d;%s;%d;%I64d;%I64d|"
    Order = namedtuple(
        "Order", BASE_FIELDS + ["stop_price"] + HR_TIME
    )  # "10;%d;%d;%d;%d;%d;%s;%d;%d;%I64d;%I64d|"
    Reject = namedtuple(
        "Reject", BASE_FIELDS + ["stop_price", "text"] + HR_TIME
    )  # "11;%d;%d;%d;%d;%d;%s;%d;%s;%d;%I64d;%I64d|"
    Other = namedtuple(
        "Reject", BASE_FIELDS[0:3] + HR_TIME
    )  # "6;%d;%d;%d;%d;%I64d;%I64d|"

    TEMPLATES = {"9": Fill, "10": Order, "11": Reject, "6": Other}

    SNAPSHOT = "s"
    INCREMENTAL = "i"

    TYPES = {SNAPSHOT: _("Snapshot"), INCREMENTAL: _("Incremental")}

    def __init__(self, history):
        self.version, self.type, remainder = self._parse_header(history)
        self.entries = self._get_entries(remainder)

    def _parse_header(self, history):
        parsed = history.split(";", 2)

        if len(parsed) != 3:
            raise ParsingError(
                f"Invalid header for history string '{history}'. Expected to start with 'version;type'."
            )

        version = int(parsed[0])
        type_ = parsed[1].lower()  # Snapshot = 'S', incremental = 'I'.

        if type_ not in self.TYPES:
            raise ParsingError(
                f"Unknown order history type '{type_}'. Expected one of: {', '.join(self.TYPES.keys())}"
            )

        return version, type_, parsed[2]

    def _get_entries(self, parsed):

        for entry in parsed.split("|")[:-1]:
            parsed = entry.split(";")

            try:
                yield self.TEMPLATES[parsed[0]](*parsed[1:])
            except KeyError:
                raise ParsingError(
                    f"Cannot parse order history sequence {reprlib.repr(parsed)}. Templates are only "
                    f"available for strings starting with: {', '.join(list(self.TEMPLATES.keys()))}."
                )

            except TypeError as e:
                raise ParsingError(
                    f"Cannot parse order history sequence {reprlib.repr(parsed)}."
                ) from e

    def __next__(self):
        return next(self.entries)

    def __iter__(self):
        return self.entries
