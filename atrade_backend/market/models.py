from django.utils.translation import ugettext_lazy as _

from model_utils.models import TimeStampedModel
from wtfix.core.exceptions import TagNotFound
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
        help_text=_("The unique security identifier."),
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
        help_text=_("Overall / total quantity (i.e. number of shares)"),
    )

    symbol = fields.FIXCharField(
        _("symbol"),
        tag=55,
        max_length=50,
        blank=True,
        help_text=_(
            "Ticker symbol. Common, 'human understood' representation of the security."
        ),
    )

    settl_type = fields.FIXCharField(
        _("settlement type"),
        tag=63,
        max_length=1,
        help_text=_("Indicates order settlement period."),
    )

    ex_destination = fields.FIXCharField(
        _("exchange destination"),
        tag=100,
        max_length=150,
        help_text=_(
            "Execution destination as defined by institution when order is entered."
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
        _("description"), tag=107, max_length=150, help_text=_("Security description.")
    )

    security_type = fields.FIXCharField(
        _("type"), tag=167, max_length=150, help_text=_("Indicates type of security.")
    )

    security_exchange = fields.FIXCharField(
        _("description"),
        tag=207,
        max_length=150,
        help_text=_("Market used to help identify a security."),
    )

    issue_date = fields.FIXDateField(
        _("issue date"),
        tag=225,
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
        _("market depth"), tag=264, help_text=_("Depth of market for Book Snapshot.")
    )

    security_trading_status = fields.FIXIntegerField(
        _("trading status"),
        tag=326,
        help_text=_("Identifies the trading status applicable to the transaction."),
    )

    min_trade_vol = fields.FIXIntegerField(
        _("min trading vol"),
        tag=562,
        help_text=_("The minimum trading volume for a security."),
    )

    settl_price = fields.FIXIntegerField(
        _("settlement price"), tag=730, null=True, help_text=_("Settlement price.")
    )

    channel = fields.FIXCharField(
        _("channel"),
        tag=9952,
        max_length=150,
        help_text=_("Instrument Channel (group)."),
    )

    remark_tag = fields.FIXCharField(
        _("remarks"), tag=10196, max_length=150, help_text=_("Free text remarks.")
    )

    reference_price = fields.FIXIntegerField(
        _("reference price"),
        tag=10197,
        help_text=_("Manually entered reference price."),
    )

    instrument_expired = fields.FIXBooleanField(
        _("expired"),
        tag=16458,
        default=False,
        help_text=_("Instrument expiration flag."),
    )

    closed_period = fields.FIXBooleanField(
        _("closed period"),
        tag=10200,
        default=False,
        help_text=_("This Flag shows if security is in Closed Period."),
    )

    @classmethod
    def from_message(cls, message):
        """
        Extract custom fields and repeating groups.

        :param message: A Security Definition (i.e. MsgType "d") message.
        :return: A new Security instance with all fields extracted from 'message'.
        """
        new = super().from_message(message)

        try:
            # Closed period
            new.closed_period = cls._meta.get_field("closed_period").get_prep_value(
                message[10200].as_bool
            )
        except TagNotFound:
            new.closed_period = False

        # Listing date
        try:
            events = message.get_group(Tag.NoEvents)
            for event in events:
                if event[Tag.EventType] == 5:
                    new.listing_date = cls._meta.get_field(
                        "listing_date"
                    ).get_prep_value(event[Tag.EventDate].as_str)
                    break
        except TagNotFound:
            # Not a required field - skip
            pass

        # Display name
        alt_ids = message.get_group(Tag.NoSecurityAltID)
        for id_ in alt_ids:
            new.name = id_[Tag.SecurityAltID].as_str

        return new
