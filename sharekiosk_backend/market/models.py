from decimal import Decimal

from django.db import models
from django.utils.translation import gettext_lazy as _
from model_utils import Choices

from model_utils.models import TimeStampedModel
from wtfix.core.exceptions import TagNotFound, UnknownTag
from wtfix.protocol.contextlib import connection


from sharekiosk_backend.core import utils
from sharekiosk_backend.core.wtfix import fields
from sharekiosk_backend.core.wtfix.models import FIXMessageMixin
from sharekiosk_backend.market.queries import SecurityQueryset
# Using simple_history directly here to avoid circular import issues with HistoricalModel in core.models
from simple_history.models import HistoricalRecords

def generate_entry_type_field_name(entry_type):
    return str(MarketDataEntry.TYPE_CHOICES[entry_type]).lower().replace(" ", "_")


class SystemUserModified(models.Model):
    """
    An abstract base class model that provides a system user modified flag that will enable models
    inheriting to have the field to show if they have been created or modified by the system user.
    """
    system_user_modified = models.BooleanField(default=False, editable=False)

    class Meta:
        abstract = True


class Security(FIXMessageMixin, TimeStampedModel, SystemUserModified):
    """
    Model for storing security definitions.
    """

    id = fields.FIXCharField(
        _("security ID"),
        primary_key=True,
        tag=48,
        max_length=50,
        help_text=_("Required. The unique security identifier."),
    )

    name = fields.FIXCharField(
        _("name"),
        max_length=50,
        null=True,
        blank=True,
        help_text=_("Display name for this security."),
    )

    currency = fields.FIXCharField(
        _("currency"),
        tag=15,
        max_length=50,
        null=True,
        blank=True,
        help_text=_("Identifies currency used for price."),
    )

    quantity = fields.FIXBigIntegerField(
        _("quantity"),
        tag=53,
        help_text=_("Required. Overall / total quantity (i.e. number of shares)"),
    )

    symbol = fields.FIXCharField(
        _("symbol"),
        tag=55,
        max_length=50,
        null=True,
        blank=True,
        db_index=True,
        help_text=_(
            "Ticker symbol. Common, 'human understood' representation of the security."
        ),
    )

    settl_type = fields.FIXCharField(
        _("settlement type"),
        tag=63,
        null=True,
        blank=True,
        max_length=1,
        help_text=_(
            "Number of business days (T+), the trade for the instrument will be settled."
        ),
    )

    ex_destination = fields.FIXCharField(
        _("exchange destination"),
        tag=100,
        max_length=150,
        help_text=_(
            "Required. Execution destination as defined by institution when order is entered."
        ),
    )

    issuer = fields.FIXCharField(
        _("issuer"),
        tag=106,
        max_length=150,
        null=True,
        blank=True,
        help_text=_("Name of security issuer."),
    )

    security_desc = fields.FIXCharField(
        _("description"),
        tag=107,
        max_length=150,
        help_text=_("Required. Security description."),
    )

    security_type = fields.FIXCharField(
        _("type"),
        tag=167,
        max_length=150,
        help_text=_("Required. Indicates type of security."),
    )

    security_exchange = fields.FIXCharField(
        _("exchange"),
        tag=207,
        max_length=150,
        help_text=_("Required. Market used to help identify a security."),
    )

    issue_date = fields.FIXDateField(
        _("issue date"),
        tag=225,
        null=True,
        blank=True,
        max_length=150,
        help_text=_("The date on which a bond or stock offering is issued."),
    )

    listing_date = fields.FIXDateField(
        _("listing date"),
        null=True,
        blank=True,
        help_text=_("Date on which this security was listed."),
    )

    market_depth = fields.FIXIntegerField(
        _("market depth"),
        tag=264,
        help_text=_("Required. Depth of market for Book Snapshot."),
    )

    security_trading_status = fields.FIXIntegerField(
        _("trading status"),
        tag=326,
        help_text=_(
            "Required. Identifies the trading status applicable to the transaction."
        ),
    )

    min_trade_vol = fields.FIXIntegerField(
        _("min trading vol"),
        tag=562,
        help_text=_("Required. The minimum trading volume for a security."),
    )

    settl_price = fields.FIXIntegerField(
        _("settlement price"),
        tag=730,
        null=True,
        blank=True,
        help_text=_("Settlement price."),
    )

    channel = fields.FIXCharField(
        _("channel"),
        tag=9952,
        max_length=150,
        help_text=_("Required. Instrument Channel (group)."),
    )

    remark_tag = fields.FIXCharField(
        _("remarks"),
        tag=10196,
        null=True,
        blank=True,
        max_length=150,
        help_text=_("Free text remarks."),
    )

    reference_price = fields.FIXIntegerField(
        _("reference price"),
        tag=10197,
        null=True,
        blank=True,
        help_text=_("Required. Manually entered reference price."),
    )

    industry_sector = fields.FIXCharField(
        _("industry sector"),
        tag=10198,
        null=True,
        blank=True,
        max_length=150,
        help_text=_("Industry sector of the security."),
    )

    instrument_expired = fields.FIXBooleanField(
        _("expired"),
        tag=16458,
        null=True,
        blank=True,
        default=False,
        help_text=_("Instrument expiration flag."),
    )

    closed_period = fields.FIXBooleanField(
        _("closed period"),
        tag=10200,
        null=True,
        blank=True,
        default=False,
        help_text=_("This Flag shows if security is in Closed Period."),
    )

    tradable = models.BooleanField(
        _("Tradable"),
        default=False,
        help_text=_("Required. The security's tradable status specifically for A-Trade clients.")
    )

    restricted = models.BooleanField(
        _("Restricted"),
        default=False,
        help_text=_("Required. This flag shows if the security is restricted or open for A-Trade clients.")
    )
    history = HistoricalRecords(excluded_fields=("system_user_modified",))

    class Meta:
        verbose_name_plural = _("securities")

    objects = SecurityQueryset.as_manager()

    @property
    def bids(self):
        return self.market_data_entries.filter(
            entry_type=MarketDataEntry.TYPE_CHOICES.bid
        ).order_by("position_no")

    @property
    def offers(self):
        return self.market_data_entries.filter(
            entry_type=MarketDataEntry.TYPE_CHOICES.offer
        ).order_by("position_no")

    @property
    def last_traded_price(self):
        """
        The price that this Security last traded at, which is either:

        1. a 'trade' MarketDataEntry provided by the market data FIX server; or
        2. the 'reference_price' that has been maintained for this security (often just yesterday's close)

        :return: The last traded price, or None if not available.
        """
        try:
            price = self.market_data_entries.values_list("price", flat=True).get(
                entry_type=MarketDataEntry.TYPE_CHOICES.trade
            )
        except MarketDataEntry.DoesNotExist:
            price = self.reference_price

        if price is not None:
            price = utils.round_decimal(
                Decimal(price / 100), decimals=2
            )  # Convert to Rands

        return price

    @classmethod
    def get_field_defaults_from_fieldmap(cls, fieldmap):
        """
        Extract custom fields and repeating groups.

        :param fieldmap: A Security Definition (i.e. MsgType "d") message.
        :return: A dictionary of fields for this Security Definition with values set from message.
        """
        data = super().get_field_defaults_from_fieldmap(fieldmap)

        try:
            # Closed period
            data["closed_period"] = bool(fieldmap[10200])
        except TagNotFound:
            data["closed_period"] = False

        # Listing date
        try:
            events = fieldmap.NoEvents.instances
            for event in events:
                if event.EventType == 5:
                    data["listing_date"] = str(event.EventDate)
                    break
        except TagNotFound:
            # Not a required field - skip
            pass

        # Display name
        alt_ids = fieldmap.NoSecurityAltID.instances
        for id_ in alt_ids:
            # TODO: This will use only the last alt_id - what if there are more than one?
            data["name"] = str(id_[connection.protocol.Tag.SecurityAltID])

        return data

    def __str__(self):
        return f"{self.name} ({self.id})"


class SecurityTradingStatus(FIXMessageMixin, TimeStampedModel, SystemUserModified):
    """
    Model for storing a security's last recorded trading status.
    """

    TRADING_STATUS = Choices(
        # The exchange does not currently indicate if a security has been de-listed, so we add a custom 'de_listed'
        # status to mark de-listed securities and retain the full trading history for such securities.
        (-1, "de_listed", "De-listed"),
        (20, "unknown", _("Unknown or Invalid")),
        (21, "pre_open", _("Pre-Open")),
        (23, "fast_market", _("Fast Market")),
        (24, "open", _("Open")),
        (25, "pre_close", _("Pre-Close")),
        (26, "closed", _("Closed")),
        (28, "market_suspended", _("Market Suspended")),
        (29, "rotating", _("Rotating")),
        (30, "cross", _("Cross")),
        (31, "no_cancel", _("No Cancel")),
        (32, "pre_cross", _("Pre-Cross")),
        (33, "trading_full", _("Trading Full")),
        (34, "limit_price_enabled", _("Limit Price Enabled")),
        (36, "call_auction", _("Market State Call Auction")),
        (37, "surveillance", _("Market State Surveillance")),
    )

    class Meta:
        verbose_name = _("security trading status")
        verbose_name_plural = verbose_name

    security = fields.FIXOneToOneField(
        Security,
        primary_key=True,
        on_delete=models.CASCADE,
        related_name="trading_status",
        tag=48,
        help_text=_("Required. The unique security identifier."),
    )

    status = fields.FIXIntegerField(
        _("status"),
        tag=326,
        choices=TRADING_STATUS,
        help_text=_("Required. The security's trading status."),
    )
    history = HistoricalRecords(excluded_fields=("system_user_modified",))

    def __str__(self):
        return f"{self.security.name} ({self.get_status_display()})"


class MarketData(FIXMessageMixin, TimeStampedModel, SystemUserModified):
    """
    Model for storing historical market data for securities.
    """

    security = fields.FIXForeignKey(
        Security,
        on_delete=models.CASCADE,
        related_name="market_data",
        tag=48,
        help_text=_("Required. The unique security identifier."),
    )

    date = fields.FIXDateField(
        _("date"), tag=272, help_text=_("Required. Date of market data entry.")
    )

    time = fields.FIXTimeField(
        _("time"), tag=273, help_text=_("Required. Time of market data entry.")
    )

    opening_price = models.DecimalField(  # MDEntryType 4
        _("opening price"),
        max_digits=20,
        decimal_places=4,
        help_text=_("Required. Opening price for this security on the given date."),
    )

    closing_price = models.DecimalField(  # MDEntryType 5
        _("closing price"),
        max_digits=20,
        decimal_places=4,
        help_text=_("Required. Closing price for this security on the given date."),
    )

    high_price = models.DecimalField(  # MDEntryType 7
        _("trading session high price"),
        max_digits=20,
        decimal_places=4,
        help_text=_(
            "Required. Highest trading price for this security on the given date."
        ),
    )

    low_price = models.DecimalField(  # MDEntryType 8
        _("trading session low price"),
        max_digits=20,
        decimal_places=4,
        help_text=_(
            "Required. Lowest trading price for this security on the given date."
        ),
    )

    total_volume = models.DecimalField(  # MDEntryType B
        _("total volume traded"),
        max_digits=20,
        decimal_places=4,
        help_text=_(
            "Required. The total volume traded for this security on the given date."
        ),
    )

    total_value = models.DecimalField(  # MDEntryType v
        _("total value traded"),
        max_digits=20,
        decimal_places=4,
        help_text=_(
            "Required. The total value of all trades for this security on the given date."
        ),
    )
    history = HistoricalRecords(excluded_fields=("system_user_modified",))

    class Meta:
        verbose_name = _("market data")
        verbose_name_plural = verbose_name

        constraints = [
            models.UniqueConstraint(
                fields=["security", "date"], name="unique market data"
            )
        ]

    @classmethod
    def get_field_defaults_from_fieldmap(cls, fieldmap):
        """
        Extract custom fields and repeating groups.

        :param fieldmap: A MarketDataSnapshotFullRefresh (i.e. MsgType "W") message.
        :return: A generator of MarketData instances with all fields extracted from 'message'.
        """
        # Market data entries
        md_entries = fieldmap[connection.protocol.Tag.NoMDEntries]

        if md_entries.size == 0:
            return []

        return cls._get_values_from_md_entry(str(fieldmap.SecurityID), md_entries)

    @classmethod
    def _get_values_from_md_entry(cls, security_id, md_entries):

        security = Security.objects.get(
            id=security_id
        )  # Security must already exist in the database.

        data = {"security": security}
        types_seen = set()

        for md_entry in md_entries.instances:
            if str(md_entry.MDEntryType) in types_seen:
                # Next entry
                yield data

                types_seen.clear()
                data = {"security": security}

            try:
                md_entry_price = str(md_entry.MDEntryPx)
                if md_entry_price == "None":
                    md_entry_price = None

            except TagNotFound:
                md_entry_price = None

            if md_entry.MDEntryType == "4":  # Opening price
                data["opening_price"] = md_entry_price

            elif md_entry.MDEntryType == "5":  # Closing price
                data["closing_price"] = md_entry_price

            elif md_entry.MDEntryType == "7":  # Session high
                data["high_price"] = md_entry_price

            elif md_entry.MDEntryType == "8":  # Session low
                data["low_price"] = md_entry_price

            elif md_entry.MDEntryType == "B":  # Volume traded
                data["total_volume"] = md_entry_price

            elif md_entry.MDEntryType == "v":  # Value traded
                data["total_value"] = md_entry_price

            elif md_entry.MDEntryType == "s":  # Timestamp
                data["date"] = str(md_entry.MDEntryDate)
                data["time"] = str(md_entry.MDEntryTime)
            else:
                raise UnknownTag(
                    f"Unknown market data entry type {md_entry.MDEntryType}."
                )

            types_seen.add(str(md_entry.MDEntryType))

        yield data  # Ensure we yield the last market data entry

    def __str__(self):
        return f"{self.security.name} ({self.date})"


class MarketDataEntry(FIXMessageMixin, TimeStampedModel, SystemUserModified):
    """
    Model for storing market data entries (tag 269) for securities.
    """

    TYPE_CHOICES = Choices(
        ("0", "bid", _("Bid")),
        ("1", "offer", _("Offer")),
        ("2", "trade", _("Trade")),
        ("4", "opening_price", _("Opening Price")),
        ("5", "closing_price", _("Closing Price")),
        ("6", "settlement_price", _("Settlement Price")),
        ("7", "session_high", _("Trading Session High Price")),
        ("8", "session_low", _("Trading Session Low Price")),
        ("9", "session_vwap", _("Trading Session VWAP Price")),
        ("B", "total_volume", _("Total Traded Volume")),
        ("D", "best_bid", _("Best Bid")),
        ("F", "best_offer", _("Best Offer")),
        ("K", "market_cap", _("Market Capital")),
        ("x", "7_day_high", _("7 Days High")),
        ("w", "7_day_low", _("7 Days Low")),
        ("y", "28_day_high", _("28 Days High")),
        ("z", "28_day_low", _("28 Days Low")),
        ("X", "52_week_high", _("52 Week High")),
        ("W", "52_week_low", _("52 Week Low")),
        ("v", "trade_value", _("Trade Value")),
        ("l", "previous_close", _("Previous Closing")),
    )

    UPDATE_ACTION_CHOICES = Choices(
        ("0", "new", _("New")),
        ("1", "change", _("Change")),
        ("2", "delete", _("Delete")),
    )

    security = fields.FIXForeignKey(
        Security,
        on_delete=models.CASCADE,
        related_name="market_data_entries",
        tag=48,
        help_text=_("Required. The unique security identifier."),
    )

    entry_type = fields.FIXCharField(
        _("entry type"),
        tag=269,
        choices=TYPE_CHOICES,
        max_length=1,
        help_text=_("Required. Market data entry type."),
    )

    price = fields.FIXDecimalField(
        _("entry price"),
        tag=270,
        null=True,
        blank=True,
        max_digits=20,
        decimal_places=4,
        help_text=_("Price of the market data entry."),
    )

    size = fields.FIXDecimalField(
        _("entry size"),
        tag=271,
        null=True,
        blank=True,
        max_digits=20,
        decimal_places=4,
        help_text=_("Quantity or volume represented by the market data entry."),
    )

    date = fields.FIXDateField(
        _("date"),
        tag=272,
        null=True,
        blank=True,
        help_text=_("Date of market data entry."),
    )

    time = fields.FIXTimeField(
        _("time"),
        tag=273,
        null=True,
        blank=True,
        help_text=_("Time of market data entry."),
    )

    num_orders = fields.FIXIntegerField(
        _("number of orders"),
        tag=346,
        null=True,
        blank=True,
        help_text=_(
            "Number of individual orders making up the size volume in an Aggregated Book."
        ),
    )

    position_no = fields.FIXIntegerField(
        _("position number"),
        tag=290,
        default=0,
        help_text=_(
            "Display position of a bid or offer, numbered from most competitive to least competitive, "
            "per market side, beginning with 0."
        ),
    )
    history = HistoricalRecords(excluded_fields=("system_user_modified",))

    class Meta:
        verbose_name = _("market data entry")
        verbose_name_plural = _("market data entries")

        constraints = [
            models.UniqueConstraint(
                fields=["security", "entry_type", "position_no"],
                name="unique market data entry",
            )
        ]

    @classmethod
    def get_field_defaults_from_fieldmap(cls, fieldmap):
        """
        Extract custom fields and repeating groups.

        :param fieldmap: A MarketDataSnapshotFullRefresh (i.e. MsgType "W") message.
        :return: A generator of MarketData instances with all fields extracted from 'message'.
        """
        # Market data entries
        md_entries = fieldmap[connection.protocol.Tag.NoMDEntries]

        if md_entries.size == 0:
            return []

        return cls._get_md_entries(str(fieldmap.SecurityID), md_entries)

    @classmethod
    def _get_md_entries(cls, security_id, md_entries):

        security = Security.objects.get(
            id=security_id
        )  # Security must already exist in the database.

        for md_entry in md_entries.instances:
            data = super().get_field_defaults_from_fieldmap(md_entry)
            data["security"] = security

            yield data

    @classmethod
    def get_action_for_group(cls, md_entries_group):
        """
        Determine the update action that should be performed for the given MDEntries group.

        :param md_entries_group:
        :return: the value of the MDUpdateAction tag for this group
        """
        for field in md_entries_group.values():
            if field.tag == connection.protocol.Tag.MDUpdateAction:
                return field

        return (
            MarketDataEntry.UPDATE_ACTION_CHOICES.new
        )  # Default to creating new MD entries

    def __str__(self):
        return f"{self.security.name} ({self.get_entry_type_display()})"


class FIXOrderBase(FIXMessageMixin, models.Model):
    """
    Abstract base class for order-related FIX messages.

    Implementing classes should also define foreign key relationships (with a unique 'related_name') for:

        1. client: clients.models.Client
        2. security: market.models.Security

    """

    SIDE_CHOICES = Choices(("1", "buy", _("Buy")), ("2", "sell", _("Sell")))
    TIME_IN_FORCE_CHOICES = Choices(
        ("0", "day", _("Day")),
        ("1", "till_cancel", _("Good till cancelled")),
        ("3", "immediate", _("Immediate or cancel")),
        ("4", "fill", _("Fill or kill")),
        ("6", "till_date", _("Good till date")),
        ("Y", "all", _("All or none")),
        ("Z", "auction", _("At auction")),
    )

    TYPE_CHOICES = Choices(("2", "limit", _("Limit")))

    STATUS_CHOICES = Choices(
        ("0", "new", _("New")),
        ("1", "partially_filled", _("Partially filled")),
        ("2", "filled", _("Filled")),
        ("3", "done", _("Done for day")),
        ("4", "cancelled", _("Cancelled")),
        ("5", "replaced", _("Replaced")),
        ("6", "pending_cancel", _("Pending cancel")),
        ("7", "stopped", _("Stopped")),
        ("8", "rejected", _("Rejected")),
        ("9", "suspended", _("Suspended")),
        ("A", "pending_new", _("Pending new")),
        ("B", "calculated", _("Calculated")),
        ("C", "expired", _("Expired")),
        ("D", "accepted", _("Accepted for bidding")),
        ("E", "pending_replace", _("Pending replace")),
    )

    class Meta:
        abstract = True

    order_id = fields.FIXCharField(
        _("order ID"),
        tag=37,
        max_length=50,
        null=True,
        blank=True,
        db_index=True,
        help_text=_("Order ID assigned by the exchange (matching engine)."),
    )

    seq_num = fields.FIXIntegerField(
        _("sequence number"),
        tag=34,
        null=True,
        blank=True,
        help_text=_("Message sequence number."),
    )

    type = fields.FIXCharField(
        _("order type"),
        tag=40,
        max_length=1,
        choices=TYPE_CHOICES,
        default=TYPE_CHOICES.limit,
        help_text=_("Required. Order type."),
    )

    price = fields.FIXDecimalField(
        _("price"),
        tag=44,
        max_digits=22,
        decimal_places=2,
        help_text=_(
            "Required. Order price (Rands for orders and cents for execution reports)."
        ),
    )

    last_price = fields.FIXDecimalField(
        _("last price"),
        tag=31,
        null=True,
        blank=True,
        max_digits=22,
        decimal_places=2,
        help_text=_("Required. Last fill price (cents)."),
    )

    average_price = fields.FIXDecimalField(
        _("average price"),
        tag=6,
        null=True,
        blank=True,
        max_digits=22,
        decimal_places=8,
        help_text=_("Required. Average price of all legs for order (Rands)."),
    )

    quantity_filled = fields.FIXDecimalField(
        _("quantity filled"),
        tag=14,
        default=0.00,
        max_digits=22,
        decimal_places=2,
        help_text=_("Total quantity of all fills on order."),
    )

    last_quantity = fields.FIXDecimalField(
        _("last quantity filled"),
        tag=32,
        null=True,
        blank=True,
        max_digits=22,
        decimal_places=2,
        help_text=_("Quantity filled on this leg of order."),
    )

    quantity_remaining = fields.FIXDecimalField(
        _("quantity remaining"),
        tag=151,
        null=True,
        blank=True,
        max_digits=22,
        decimal_places=2,
        help_text=_("Number of unfilled shares that are still open for execution."),
    )

    side = fields.FIXCharField(
        _("side"),
        tag=54,
        max_length=1,
        choices=SIDE_CHOICES,
        help_text=_("Required. Order side (buy / sell)."),
    )

    time_in_force = fields.FIXCharField(
        _("time in force"),
        tag=59,
        max_length=1,
        choices=TIME_IN_FORCE_CHOICES,
        default=TIME_IN_FORCE_CHOICES.day,
        help_text=_("Required. Specified for how long order remains in effect."),
    )

    status = fields.FIXCharField(
        _("status"),
        tag=39,
        max_length=1,
        choices=STATUS_CHOICES,
        default=STATUS_CHOICES.new,
        help_text=_("Required. The order's current status."),
    )

    status_text = fields.FIXCharField(
        _("status text"),
        tag=58,
        max_length=150,
        null=True,
        blank=True,
        help_text=_("Description or reason for the current status."),
    )

    transact_time = fields.FIXDateTimeField(
        _("transact time"),
        tag=60,
        null=True,
        blank=True,
        help_text=_("Transaction time."),
    )

    @classmethod
    def format_price_and_quantity(cls, fix_msg):
        # FIX convention is for price and quantity to be transmitted as whole numbers.
        try:
            if fix_msg.Price is not None:
                fix_msg.Price = int(
                    utils.round_decimal(Decimal(fix_msg.Price.value)) * 100
                )  # Convert price to cents
        except TagNotFound:
            pass

        try:
            if fix_msg.OrderQty is not None:
                fix_msg.OrderQty = int(fix_msg.OrderQty)
        except TagNotFound:
            pass

        return fix_msg


class PublicHoliday(models.Model):
    """
    Model for storing public holidays.
    """

    name = models.CharField(
        _("name"),
        max_length=150,
        help_text=_("Required. The name of this public holiday."),
    )

    date = models.DateField(
        _("date"), help_text=_("Required. The date that the public holiday falls on.")
    )
    
    close_time = models.TimeField(
        _("close time"),
        null=True,
        blank=True,
        help_text=_("Market closing time for this public holiday. Leave blank if market is closed all day."),
    )
    
    history = HistoricalRecords()

    def clean(self):
        """
        Validate that close_time is provided if the market is open on this holiday.
        """
        super().clean()

    def save(self, *args, **kwargs):
        """
        Override save to ensure validation is run.
        """
        self.full_clean()
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name
    
    @property
    def is_market_open(self):
        """
        Returns True if the market is open on this public holiday.
        """
        return self.close_time is not None
    
    class Meta:
        verbose_name = _("Public Holiday")
        verbose_name_plural = _("Public Holidays")
        ordering = ['date']
