from decimal import Decimal

from django.db import models
from django.utils.translation import ugettext_lazy as _
from model_utils import Choices

from model_utils.models import TimeStampedModel
from wtfix.core.exceptions import TagNotFound, UnknownTag
from wtfix.protocol.common import Tag

from atrade_backend.core.wtfix import fields
from atrade_backend.core.wtfix.models import FIXMessageMixin


class Security(FIXMessageMixin, TimeStampedModel):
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
            "Required. Number of business days (T+), the trade for the instrument will be settled."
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
        _("description"),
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
        help_text=_("Required. The date on which a bond or stock offering is issued."),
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
        _("settlement price"), tag=730, null=True, blank=True, help_text=_("Settlement price.")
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
        help_text=_("Required. Free text remarks."),
    )

    reference_price = fields.FIXIntegerField(
        _("reference price"),
        tag=10197,
        help_text=_("Required. Manually entered reference price."),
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

    class Meta:
        verbose_name_plural = _("securities")

    @classmethod
    def get_field_values_from_message(cls, message):
        """
        Extract custom fields and repeating groups.

        :param message: A Security Definition (i.e. MsgType "d") message.
        :return: A dictionary of fields for this Security Definition with values set from message.
        """
        data = super().get_field_values_from_message(message)

        try:
            # Closed period
            data["closed_period"] = cls._meta.get_field("closed_period").clean(
                message[10200].as_bool,
                None
            )
        except TagNotFound:
            data["closed_period"] = False

        # Listing date
        try:
            events = message.get_group(Tag.NoEvents)
            for event in events:
                if event[Tag.EventType] == 5:
                    data["listing_date"] = cls._meta.get_field(
                        "listing_date"
                    ).clean(event[Tag.EventDate].as_str, None)
                    break
        except TagNotFound:
            # Not a required field - skip
            pass

        # Display name
        alt_ids = message.get_group(Tag.NoSecurityAltID)
        for id_ in alt_ids:
            # TODO: This will use only the last alt_id - what if there are more than one?
            data["name"] = cls._meta.get_field("name").clean(id_[Tag.SecurityAltID].as_str, None)

        return data

    def __str__(self):
        return f"{self.name} ({self.id})"


class SecurityTradingStatus(FIXMessageMixin, TimeStampedModel):
    """
    Model for storing a security's last recorded trading status.
    """

    TRADING_STATUS = Choices(
        (20, _("Unknown or Invalid")),
        (21, _("Pre-Open")),
        (23, _("Fast Market")),
        (24, _("Open")),
        (25, _("Pre-Close")),
        (26, _("Closed")),
        (28, _("Market Suspended")),
        (29, _("Rotating")),
        (30, _("Cross")),
        (31, _("No Cancel")),
        (32, _("Pre-Cross")),
        (33, _("Trading Full")),
        (34, _("Limit Price Enabled")),
        (36, _("Market State Call Auction")),
        (37, _("Market State Surveillance")),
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
        help_text=_("Required. The security's trading status.")
    )

    def __str__(self):
        return f"{self.security.name} ({self.get_status_display()})"


class MarketData(FIXMessageMixin, TimeStampedModel):
    """
    Model for storing market data for securities.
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
        max_digits=13,
        decimal_places=4,
        help_text=_("Required. Opening price for this security on the given date."),
    )

    closing_price = models.DecimalField(  # MDEntryType 5
        _("opening price"),
        max_digits=13,
        decimal_places=4,
        help_text=_("Required. Opening price for this security on the given date."),
    )

    high_price = models.DecimalField(  # MDEntryType 7
        _("trading session high price"),
        max_digits=13,
        decimal_places=4,
        help_text=_(
            "Required. Highest trading price for this security on the given date."
        ),
    )

    low_price = models.DecimalField(  # MDEntryType 8
        _("trading session low price"),
        max_digits=13,
        decimal_places=4,
        help_text=_(
            "Required. Lowest trading price for this security on the given date."
        ),
    )

    total_volume = models.DecimalField(  # MDEntryType B
        _("total volume traded"),
        max_digits=13,
        decimal_places=4,
        help_text=_(
            "Required. The total volume traded for this security on the given date."
        ),
    )

    total_value = models.DecimalField(  # MDEntryType v
        _("total value traded"),
        max_digits=13,
        decimal_places=4,
        help_text=_(
            "Required. The total value of all trades for this security on the given date."
        ),
    )

    class Meta:
        verbose_name = _("market data")
        verbose_name_plural = verbose_name
        unique_together = ("security", "date")

    @classmethod
    def get_field_values_from_message(cls, message):
        """
        Extract custom fields and repeating groups.

        :param message: A MarketDataSnapshotFullRefresh (i.e. MsgType "W") message.
        :return: A generator of MarketData instances with all fields extracted from 'message'.
        """
        # Market data entries
        md_entries = message.get_group(Tag.NoMDEntries)

        if md_entries.size == 0:
            return []

        return cls._get_values_from_md_entry(message.SecurityID.as_str, md_entries)

    @classmethod
    def _get_values_from_md_entry(cls, security_id, md_entries):

        security = Security.objects.get(id=security_id)  # Security must already exist in the database.

        data = {"security": security}
        types_seen = set()

        for md_entry in md_entries.instances:
            if md_entry.MDEntryType.as_str in types_seen:
                # Next entry
                yield data
                types_seen.clear()
                data = {"security": security}

            if md_entry.get(Tag.MDEntryPx, 0) == -2_147_483_648:
                # No value available
                continue

            if md_entry.MDEntryType == 4:  # Opening price
                data["opening_price"] = Decimal(md_entry.MDEntryPx.as_str)

            elif md_entry.MDEntryType == 5:  # Closing price
                data["closing_price"] = Decimal(md_entry.MDEntryPx.as_str)

            elif md_entry.MDEntryType == 7:  # Session high
                data["high_price"] = Decimal(md_entry.MDEntryPx.as_str)

            elif md_entry.MDEntryType == 8:  # Session low
                data["low_price"] = Decimal(md_entry.MDEntryPx.as_str)

            elif md_entry.MDEntryType == "B":  # Volume traded
                data["total_volume"] = Decimal(md_entry.MDEntryPx.as_str)

            elif md_entry.MDEntryType == "v":  # Value traded
                data["total_value"] = Decimal(md_entry.MDEntryPx.as_str)

            elif md_entry.MDEntryType == "s":  # Timestamp
                data["date"] = md_entry.MDEntryDate.as_str
                data["time"] = md_entry.MDEntryTime.as_str
            else:
                raise UnknownTag(
                    f"Unknown market data entry type {md_entry.MDEntryType}."
                )

            types_seen.add(md_entry.MDEntryType.as_str)

        yield data  # Ensure we yield the last market data entry

    def __str__(self):
        return f"{self.security.name} ({self.date})"
