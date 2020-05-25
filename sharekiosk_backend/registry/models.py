from decimal import Decimal

from django.db import models
from django.db.models import Sum, Min, Q
from django.utils.functional import cached_property
from django.utils.translation import ugettext_lazy as _
from model_utils import Choices
from model_utils.models import TimeStampedModel

from sharekiosk_backend.core import utils
from sharekiosk_backend.core.validators import isdigit
from sharekiosk_backend.market.models import Security


class Account(TimeStampedModel):
    STATUS_CHOICES = Choices(
        (0, _("Disabled (inactive)")),
        (1, _("Enabled (active)")),
        (2, _("Close cancel only")),
        (4, _("Margin call")),
        (8, _("Closed")),
        (16, _("Pending delete")),
        (32, _("Cancel only")),
        (-2147483648, _("Removed")),
    )

    account_id = models.CharField(
        _("registry account ID"),
        max_length=36,
        db_index=True,
        help_text=_("The unique account identifier that was assigned by the registry."),
    )

    client_id = models.CharField(
        _("registry client ID"),
        max_length=36,
        help_text=_("The unique client identifier that was assigned by the registry."),
    )

    broker_id = models.CharField(
        _("registry broker ID"),
        max_length=36,
        help_text=_(
            "The registry-issued identifier of the brokerage firm that the account belongs to."
        ),
    )

    balance = models.DecimalField(
        _("total cash"),
        decimal_places=6,
        max_digits=18,
        help_text=_("Total cash balance."),
    )

    available = models.DecimalField(
        _("available cash"),
        decimal_places=6,
        max_digits=18,
        help_text=_("Total cash available."),
    )

    locked = models.DecimalField(
        _("locked cash"),
        decimal_places=6,
        max_digits=18,
        help_text=_("Total locked cash (unavailable)."),
    )

    last_update_time = models.DateTimeField(
        _("last update time"),
        help_text=_("Last time the account was updated by the registry."),
    )

    status = models.IntegerField(
        _("account status"),
        choices=STATUS_CHOICES,
        default=0,
        help_text=_(
            "Status of this account (e.g. active, inactive, liquidation only)."
        ),
    )

    class Meta:
        verbose_name = _("accounts")
        verbose_name_plural = _("accounts")
        unique_together = ("account_id", "client_id", "broker_id")

    @property
    def broker_balance(self):
        # TODO: Also update broker balances based on trades?
        return self.balance

    @property
    def broker_available(self):
        return self.available - self.broker_locked

    @cached_property
    def broker_locked(self):
        return (
            self._get_locked_cash_unsynced_buys()
            - self._get_recently_inactive_buys_quantity_cash()
        )

    @classmethod
    def get_opening_balance(cls, account_id):
        """
        WORKAROUND: Use current Account and Transaction log to calculate the opening cash balances for the given
        Client account_id

        :param account_id: The account_id of the Client to calculate the opening balances for.
        :return: a dictionary of Security IDs and their corresponding opening balances.
        """
        total_cash_transactions = Transaction.objects.filter(
            account_id=account_id, symbol=Transaction.CASH_SYMBOL
        ).aggregate(Sum("quantity"))["quantity__sum"] or Decimal(0.00)

        try:
            current_cash = cls.objects.get(account_id).balance
        except Account.DoesNotExist:
            return None

        return abs(current_cash - total_cash_transactions)

    @classmethod
    def get_last_synced(cls, account_id):
        try:
            return cls.objects.values_list("modified", flat=True).get(
                account_id=account_id
            )
        except cls.DoesNotExist:
            return None

    def _get_locked_cash_unsynced_buys(self):
        """
        :return: The amount of cash that has been locked as part of new buy orders
        """
        from sharekiosk_backend.clients.models import MarketOrder

        unsynced_buys = MarketOrder.objects.filter(
            client__account_id=self.account_id, side=MarketOrder.SIDE_CHOICES.buy
        )

        unsynced_buys = unsynced_buys.filter(
            Q(start_date__isnull=True) | Q(start_date__gte=self.last_update_time)
        )

        total_locked = Decimal(0.00)
        for unsynced_buy in unsynced_buys:
            total_locked += unsynced_buy.trade_value_estimate

        return total_locked

    def _get_recently_inactive_buys_quantity_cash(self):
        """
        :return: The amount of cash that can be released due to orders that have been cancelled since we last
        pulled holdings.
        """
        from sharekiosk_backend.clients.models import MarketOrder
        from sharekiosk_backend.market.models_import_conflicts import Fee

        inactive_buys = MarketOrder.objects.filter(
            client__account_id=self.account_id,
            side=MarketOrder.SIDE_CHOICES.buy,
            status__in=MarketOrder.INACTIVE_STATES,
        )

        inactive_buys = inactive_buys.filter(
            Q(start_date__isnull=True)
            | Q(start_date__gte=self.last_update_time)
            | Q(transact_time__gte=self.last_update_time)
        )

        total_released = Decimal(0.00)
        for inactive_buy in inactive_buys:

            fills = inactive_buy.execution_reports.values_list(
                "id", "last_quantity", "last_price"
            ).filter(last_quantity__gt=Decimal(0.00))

            partial_fill_ids = []
            fill_costs = Decimal(0.00)

            for fill in fills:
                partial_fill_ids.append(fill[0])
                fill_costs += fill[1] * fill[2] / 100

            total_fees = Decimal(0.00)
            if partial_fill_ids:
                total_fees = Fee.objects.filter(
                    execution_report_id__in=partial_fill_ids
                ).aggregate(Sum("amount"))["amount__sum"] or Decimal(0.00)

            fill_costs += total_fees
            total_released += inactive_buy.trade_value_estimate - fill_costs

        return total_released

    def __str__(self):
        return (
            f"Cash - "
            f"{format(self.available, '.2f')} / "
            f"{format(self.locked, '.2f')} / "
            f"{format(self.balance, '.2f')}"
        )


class Position(TimeStampedModel):
    account_id = models.CharField(
        _("registry account ID"),
        max_length=36,
        db_index=True,
        help_text=_("The unique account identifier that was assigned by the registry."),
    )

    client_id = models.CharField(
        _("registry client ID"),
        max_length=36,
        help_text=_("The unique client identifier that was assigned by the registry."),
    )

    broker_id = models.CharField(
        _("registry broker ID"),
        max_length=36,
        help_text=_(
            "The registry-issued identifier of the brokerage firm that the account belongs to."
        ),
    )

    symbol = models.CharField(
        _("symbol"), max_length=36, help_text=_("Symbol for this asset.")
    )

    security_id = models.CharField(
        _("security ID"), max_length=36, help_text=_("Security ID for this asset.")
    )

    last_update_time = models.DateTimeField(
        _("last update time"),
        help_text=_("Last time the position was updated by the registry."),
    )

    balance = models.DecimalField(
        _("total quantity"),
        decimal_places=6,
        max_digits=18,
        help_text=_("Total balance."),
    )

    available = models.DecimalField(
        _("available quantity"),
        decimal_places=6,
        max_digits=18,
        help_text=_("Quantity available."),
    )

    locked = models.DecimalField(
        _("locked quantity"),
        decimal_places=6,
        max_digits=18,
        help_text=_("Quantity locked (unavailable)."),
    )

    value = models.DecimalField(
        _("value"),
        decimal_places=6,
        max_digits=18,
        help_text=_("Total value of this position"),
    )

    avg_price = models.DecimalField(
        _("average price"),
        decimal_places=6,
        max_digits=18,
        help_text=_("Average price paid to acquire this position"),
    )

    class Meta:
        verbose_name = _("position")
        verbose_name_plural = _("positions")
        unique_together = ("account_id", "client_id", "broker_id", "symbol")

    @property
    def broker_balance(self):
        # TODO: Also update broker balances based on trades?
        return self.balance

    @property
    def broker_available(self):
        return self.available - self.broker_locked

    @cached_property
    def broker_locked(self):
        return (
            self._get_locked_shares_unsynced_sells()
            - self._get_recently_inactive_sells_quantity_shares()
        )

    @classmethod
    def get_opening_balances(cls, account_id):
        """
        WORKAROUND: Use current positions and transaction log to calculate the opening balances for the given
        Client account_id

        :param account_id: The account_id of the Client to calculate the opening balances for.
        :return: a dictionary of Security IDs and their corresponding opening balances.
        """
        client_transactions = (
            Transaction.objects.filter(account_id=account_id)
            .exclude(symbol=Transaction.CASH_SYMBOL)
            .values("symbol")
            .annotate(quantity=Sum("quantity"))
        )

        current_positions = cls.objects.values("symbol", "balance").filter(account_id)

        opening_balances = {}

        for position in current_positions:
            security_id = Security.objects.values_list("id", flat=True).get(
                symbol=position["symbol"]
            )

            opening_balances[security_id] = position["balance"]

        for total_traded in client_transactions:
            security_id = Security.objects.values_list("id", flat=True).get(
                security_desc=total_traded["symbol"]
            )

            current_balance = opening_balances.get(security_id, Decimal(0.00))
            opening_balance = abs(current_balance - total_traded["quantity"])
            opening_balances[security_id] = opening_balance

        return opening_balances

    @classmethod
    def get_balance_at_date(cls, account_id, security_id, date):
        opening_balance = cls.get_opening_balances(account_id).get(
            security_id, Decimal(0.00)
        )

        traded_to_date = Transaction.get_trade_quantities_to_date(account_id, date).get(
            security_id, Decimal(0.00)
        )

        return utils.round_decimal(opening_balance + traded_to_date, decimals=0)

    @classmethod
    def get_last_synced(cls, account_id):
        position = cls.objects.filter(account_id=account_id)
        return position.aggregate(Min("modified"))["modified__min"]

    def _get_locked_shares_unsynced_sells(self):
        """
        :return: The quantity of shares that have been locked as part of new sell orders.
        """
        from sharekiosk_backend.clients.models import MarketOrder

        unsynced_sells_quantity = MarketOrder.objects.filter(
            client__account_id=self.account_id,
            side=MarketOrder.SIDE_CHOICES.sell,
            security_id=self.security_id,
        )

        unsynced_sells_quantity = unsynced_sells_quantity.filter(
            Q(start_date__isnull=True) | Q(start_date__gte=self.last_update_time)
        ).aggregate(Sum("quantity"))["quantity__sum"]

        return (
            Decimal(0.00)
            if unsynced_sells_quantity is None
            else unsynced_sells_quantity
        )

    def _get_recently_inactive_sells_quantity_shares(self):
        """
        :return: The quantity of shares that can be released due to orders that have been cancelled since we last
        retrieved the positions from the registry.
        """
        from sharekiosk_backend.clients.models import MarketOrder

        inactive_sells = MarketOrder.objects.filter(
            client__account_id=self.account_id,
            side=MarketOrder.SIDE_CHOICES.sell,
            security_id=self.security_id,
            status__in=MarketOrder.INACTIVE_STATES,
        )

        inactive_sells = inactive_sells.filter(
            Q(start_date__isnull=True)
            | Q(start_date__gte=self.last_update_time)
            | Q(transact_time__gte=self.last_update_time)
        )

        total_released = Decimal(0.00)
        for inactive_sell in inactive_sells:
            total_filled = inactive_sell.execution_reports.aggregate(
                Sum("last_quantity")
            )["last_quantity__sum"] or Decimal(0.00)

            total_released += inactive_sell.quantity - total_filled

        return total_released

    def __str__(self):
        return (
            f"{self.symbol} - "
            f"{format(self.available, '.2f')} / "
            f"{format(self.locked, '.2f')} / "
            f"{format(self.balance, '.2f')}"
        )


class Holdings(TimeStampedModel):
    STATUS_CHOICES = Choices(
        (0, _("Disabled (inactive)")),
        (1, _("Enabled (active)")),
        (2, _("Liquidation only")),
    )

    CASH_SYMBOL = "CashFund"

    account_id = models.CharField(
        _("registry broker account ID"),
        max_length=36,
        db_index=True,
        validators=[isdigit],
        help_text=_(
            "The unique broker account identifier that was assigned by the registry."
        ),
    )

    client_id = models.CharField(
        _("registry client ID"),
        max_length=36,
        validators=[isdigit],
        help_text=_("The unique client identifier that was assigned by the registry."),
    )

    broker_id = models.CharField(
        _("registry broker ID"),
        max_length=36,
        help_text=_(
            "The registry-issued identifier of the brokerage firm that the account belongs to."
        ),
    )

    last_update_time = models.DateTimeField(
        _("last update time"),
        help_text=_("Last time the account was updated by the registry."),
    )

    status = models.IntegerField(
        _("account status"),
        choices=STATUS_CHOICES,
        default=0,
        help_text=_(
            "Status of this account (e.g. active, inactive, liquidation only)."
        ),
    )

    cash_balance = models.DecimalField(
        _("total cash"),
        decimal_places=6,
        max_digits=18,
        help_text=_("Total cash balance."),
    )

    available_cash = models.DecimalField(
        _("available cash"),
        decimal_places=6,
        max_digits=18,
        help_text=_("Total cash available."),
    )

    locked_cash = models.DecimalField(
        _("locked cash"),
        decimal_places=6,
        max_digits=18,
        help_text=_("Total locked cash (unavailable)."),
    )

    # DO NOT USE!!!
    # The registry 'security_id' refers to a registry-internal identifier that does not correspond with the ID's
    # that are assigned by the exchange. As such it is pretty much useless unless you wanted to compare security_id's
    # between Holdings and Transaction instances.
    registry_security_id = models.CharField(
        _("registry security ID"),
        max_length=36,
        help_text=_("Unique security identifier assigned by the registry."),
    )

    symbol = models.CharField(_("symbol"), max_length=36, help_text=_("Asset name."))

    security_balance = models.DecimalField(
        _("security balance"),
        decimal_places=6,
        max_digits=18,
        help_text=_("Total security holding (available + locked)."),
    )

    available_security = models.DecimalField(
        _("available securities"),
        decimal_places=6,
        max_digits=18,
        help_text=_("Available security holding."),
    )

    locked_security = models.DecimalField(
        _("locked securities"),
        decimal_places=6,
        max_digits=18,
        help_text=_("Unavailable (locked) security holding."),
    )

    class Meta:
        verbose_name = _("holdings")
        verbose_name_plural = _("holdings")
        unique_together = ("account_id", "client_id", "broker_id", "symbol")

    @cached_property
    def security_id(self):
        try:
            return Security.objects.values_list("id", flat=True).get(symbol=self.symbol)
        except Security.DoesNotExist as e:
            if self.is_cash:
                raise TypeError("Cash holdings do not have a security ID.")
            else:
                raise e

    @property
    def is_cash(self):
        return self.symbol == self.CASH_SYMBOL

    @property
    def is_security(self):
        return not self.is_cash

    @property
    def balance(self):
        if self.is_security:
            return self.security_balance
        else:
            return self.cash_balance

    @property
    def broker_balance(self):
        # TODO: Also update broker balances based on trades?
        return self.balance

    @property
    def available(self):
        if self.is_security:
            return self.available_security
        else:
            return self.available_cash

    @property
    def broker_available(self):
        return self.available - self.broker_locked

    @property
    def locked(self):
        if self.is_security:
            return self.locked_security
        else:
            return self.locked_cash

    @cached_property
    def broker_locked(self):
        if self.is_security:
            return (
                self._get_locked_shares_unsynced_sells()
                - self._get_recently_inactive_sells_quantity_shares()
            )
        else:
            return (
                self._get_locked_cash_unsynced_buys()
                - self._get_recently_inactive_buys_quantity_cash()
            )

    @classmethod
    def get_opening_cash_balance(cls, account_id):
        """
        WORKAROUND: Use current holdings and transaction log to calculate the opening cash balances for the given
        Client account_id

        :param account_id: The account_id of the Client to calculate the opening balances for.
        :return: a dictionary of Security IDs and their corresponding opening balances.
        """
        total_cash_transactions = Transaction.objects.filter(
            account_id=account_id, transaction_type__in=Transaction.CASH_TYPES
        ).aggregate(Sum("quantity"))["quantity__sum"] or Decimal(0.00)

        try:
            current_cash = cls.objects.get(
                account_id=account_id, symbol=cls.CASH_SYMBOL
            ).cash_balance
        except Holdings.DoesNotExist:
            return None

        return abs(current_cash - total_cash_transactions)

    @classmethod
    def get_opening_holdings_balances(cls, account_id):
        """
        WORKAROUND: Use current holdings and transaction log to calculate the opening balances for the given
        Client account_id

        :param account_id: The account_id of the Client to calculate the opening balances for.
        :return: a dictionary of Security IDs and their corresponding opening balances.
        """
        client_transactions = (
            Transaction.objects
            .filter(account_id=account_id, transaction_type=Transaction.TYPE_CHOICES.Trade)
            .values("symbol")
            .annotate(quantity=Sum("quantity"))
        )

        current_holdings = (
            cls.objects.values("symbol", "security_balance")
            .filter(account_id=account_id, security_balance__gt=0)
            .exclude(symbol=cls.CASH_SYMBOL)
        )

        opening_balances = {}

        for holdings in current_holdings:
            security_id = Security.objects.values_list("id", flat=True).get(
                symbol=holdings["symbol"]
            )

            opening_balances[security_id] = holdings["security_balance"]

        for total_traded in client_transactions:
            security_id = Security.objects.values_list("id", flat=True).get(
                security_desc=total_traded["symbol"]
            )

            current_balance = opening_balances.get(security_id, Decimal(0.00))
            opening_balance = abs(current_balance - total_traded["quantity"])
            opening_balances[security_id] = opening_balance

        return opening_balances

    @classmethod
    def get_holdings_balance_at_date(cls, account_id, security_id, date):
        opening_balance = cls.get_opening_holdings_balances(account_id).get(
            security_id, Decimal(0.00)
        )

        traded_to_date = Transaction.get_trade_quantities_to_date(account_id, date).get(
            security_id, Decimal(0.00)
        )

        return utils.round_decimal(opening_balance + traded_to_date, decimals=0)

    @classmethod
    def get_last_synced(cls, account_id):
        holdings = Holdings.objects.filter(account_id=account_id)
        return holdings.aggregate(Min("modified"))["modified__min"]

    def _get_locked_shares_unsynced_sells(self):
        """
        :return: The quantity of shares that have been locked as part of new sell orders.
        """
        from sharekiosk_backend.clients.models import MarketOrder

        unsynced_sells_quantity = MarketOrder.objects.filter(
            client__account_id=self.account_id,
            side=MarketOrder.SIDE_CHOICES.sell,
            security_id=self.security_id,
        )

        unsynced_sells_quantity = unsynced_sells_quantity.filter(
            Q(start_date__isnull=True) | Q(start_date__gte=self.last_update_time)
        ).aggregate(Sum("quantity"))["quantity__sum"]

        return (
            Decimal(0.00)
            if unsynced_sells_quantity is None
            else unsynced_sells_quantity
        )

    def _get_recently_inactive_sells_quantity_shares(self):
        """
        :return: The quantity of shares that can be released due to orders that have been cancelled since we last
        pulled holdings.
        """
        from sharekiosk_backend.clients.models import MarketOrder

        inactive_sells = MarketOrder.objects.filter(
            client__account_id=self.account_id,
            side=MarketOrder.SIDE_CHOICES.sell,
            security_id=self.security_id,
            status__in=MarketOrder.INACTIVE_STATES,
        )

        inactive_sells = inactive_sells.filter(
            Q(start_date__isnull=True)
            | Q(start_date__gte=self.last_update_time)
            | Q(transact_time__gte=self.last_update_time)
        )

        total_released = Decimal(0.00)
        for inactive_sell in inactive_sells:
            total_filled = inactive_sell.execution_reports.aggregate(
                Sum("last_quantity")
            )["last_quantity__sum"] or Decimal(0.00)

            total_released += inactive_sell.quantity - total_filled

        return total_released

    def _get_locked_cash_unsynced_buys(self):
        """
        :return: The amount of cash that has been locked as part of new buy orders
        """
        from sharekiosk_backend.clients.models import MarketOrder

        unsynced_buys = MarketOrder.objects.filter(
            client__account_id=self.account_id, side=MarketOrder.SIDE_CHOICES.buy
        )

        unsynced_buys = unsynced_buys.filter(
            Q(start_date__isnull=True) | Q(start_date__gte=self.last_update_time)
        )

        total_locked = Decimal(0.00)
        for unsynced_buy in unsynced_buys:
            total_locked += unsynced_buy.trade_value_estimate

        return total_locked

    def _get_recently_inactive_buys_quantity_cash(self):
        """
        :return: The amount of cash that can be released due to orders that have been cancelled since we last
        pulled holdings.
        """
        from sharekiosk_backend.clients.models import MarketOrder
        from sharekiosk_backend.market.models_import_conflicts import Fee

        inactive_buys = MarketOrder.objects.filter(
            client__account_id=self.account_id,
            side=MarketOrder.SIDE_CHOICES.buy,
            status__in=MarketOrder.INACTIVE_STATES,
        )

        inactive_buys = inactive_buys.filter(
            Q(start_date__isnull=True)
            | Q(start_date__gte=self.last_update_time)
            | Q(transact_time__gte=self.last_update_time)
        )

        total_released = Decimal(0.00)
        for inactive_buy in inactive_buys:

            fills = inactive_buy.execution_reports.values_list(
                "id", "last_quantity", "last_price"
            ).filter(last_quantity__gt=Decimal(0.00))

            partial_fill_ids = []
            fill_costs = Decimal(0.00)

            for fill in fills:
                partial_fill_ids.append(fill[0])
                fill_costs += fill[1] * fill[2] / 100

            total_fees = Decimal(0.00)
            if partial_fill_ids:
                total_fees = Fee.objects.filter(
                    execution_report_id__in=partial_fill_ids
                ).aggregate(Sum("amount"))["amount__sum"] or Decimal(0.00)

            fill_costs += total_fees
            total_released += inactive_buy.trade_value_estimate - fill_costs

        return total_released

    def __str__(self):
        if self.is_cash:
            return (
                f"Cash - "
                f"{format(self.available_cash, '.2f')} / "
                f"{format(self.locked_cash, '.2f')} / "
                f"{format(self.cash_balance, '.2f')}"
            )
        else:
            return (
                f"{self.symbol} - "
                f"{format(self.available_security, '.2f')} / "
                f"{format(self.locked_security, '.2f')} / "
                f"{format(self.security_balance, '.2f')}"
            )

class Transaction(TimeStampedModel):
    # This should be moved to the newer Django choices as soon as we upgrade to Django 3
    # https://docs.djangoproject.com/en/3.0/ref/models/fields/#choices

    TYPE_CHOICES = Choices(
        (1, "Deposit", _("Deposit")),
        (2, "Withdrawal", _("Withdrawal")),
        (3, "Trade", _("Trade")),
        (4, "ComissionPay", _("Commission Return")),
        (5, "ComissionGet", _("Commission")),
        (6, "MarginCall", _("Margin Call")),
        (7, "FeePay", _("Fee Payment")),
        (8, "EOD", _("End of Day")),
        (9, "Affiliate", _("Affiliate")),
        (10, "Insurance", _("Insurance")),
        (11, "PeriodicFunding", _("Periodic Funding")),
        (12, "LiquidationPhase", _("Liquidation Phase")),
        (13, "ReferralIncome", _("Referral Income")),
        (14, "CorporateAction", _("Corporate Action")),
        (15, "CashTransfer", _("Cash Transfer")),
        (16, "ShareTransfer", _("Share Transfer")),
        (17, "InterestPay", _("Interest Pay")),
        (18, "CertificateTransfer", _("Certificate Transfer")),
        (19, "ManualPositionChange", _("Manual Position Change")),
        (20, "ShareMaterialization", _("Share Materialization")),
        (21, "ShareDematerialization", _("Share Dematerialization")),
    )

    CASH_TYPES = [
        TYPE_CHOICES.Deposit,
        TYPE_CHOICES.Withdrawal,
        TYPE_CHOICES.Trade,
        TYPE_CHOICES.ComissionPay,
        TYPE_CHOICES.FeePay,
        TYPE_CHOICES.CashTransfer,
        TYPE_CHOICES.InterestPay,
        TYPE_CHOICES.Insurance,
        TYPE_CHOICES.PeriodicFunding,
        TYPE_CHOICES.ReferralIncome,
    ]

    HOLDINGS_TYPES = [
        TYPE_CHOICES.Trade,
        TYPE_CHOICES.MarginCall,
        TYPE_CHOICES.EOD,
        TYPE_CHOICES.Affiliate,
        TYPE_CHOICES.LiquidationPhase,
        TYPE_CHOICES.CorporateAction,
        TYPE_CHOICES.ShareTransfer,
        TYPE_CHOICES.CertificateTransfer,
        TYPE_CHOICES.ShareMaterialization,
        TYPE_CHOICES.ShareDematerialization,
    ]

    SUBTYPE_CHOICES = Choices(
        (0, "Deposit", _("Simple Comission")),
        (2, "Withdrawal", _("Exchange Transaction Fee")),
        (5, "Trade", _("Securities Transaction Tax")),
        (7, "ComissionPay", _("Broker Fee")),
        (8, "ComissionGet", _("VAT")),
        (9, "MarginCall", _("Investor Protection Fund")),
    )

    account_id = models.CharField(
        _("registry broker account ID"),
        max_length=36,
        db_index=True,
        help_text=_(
            "The unique broker account identifier."
        ),
    )

    registry_id = models.CharField(
        _("registry ID"),
        max_length=36,
        db_index=True,
        unique=True,
        validators=[isdigit],
        help_text=_(
            "The unique ID for this transaction assigned by the registry."
        ),
    )

    broker_id = models.CharField(
        _("registry broker ID"),
        max_length=36,
        help_text=_(
            "The exchange-issued identifier of the brokerage firm that the account belongs to."
        ),
    )

    broker_rep_id = models.CharField(
        _("registry broker representative ID"),
        max_length=36,
        blank=True,
        help_text=_(
            "The exchange-issued identifier of the broker representative associated with the transaction."
        ),
    )

    # DO NOT USE!!!
    # The registry 'security_id' refers to a registry-internal identifier that does not correspond with the ID's
    # that are assigned by the exchange. As such it is pretty much useless unless you wanted to compare security_id's
    # between Holdings and Transaction instances.
    registry_security_id = models.CharField(
        _("registry security ID"),
        max_length=36,
        blank=True,  # Not provided for various transaction types
        help_text=_("Unique security identifier assigned by the registry."),
    )

    symbol = models.CharField(
        _("symbol"),
        max_length=150,
        blank=True,  # Not provided for various transaction types
        help_text=_("Asset name.")
    )

    date = models.DateTimeField(_("date"), help_text=_("The date of the transaction."))

    quantity = models.DecimalField(
        _("quantity"),
        decimal_places=6,
        max_digits=18,
        blank=True,  # Not provided for various transaction types
        null=True,
        help_text=_("Indicates the transaction size."),
    )

    price = models.DecimalField(
        _("price"),
        decimal_places=6,
        max_digits=18,
        blank=True,  # Not provided for various transaction types
        null=True,
        help_text=_("Indicates the price at which the transaction was processed."),
    )

    trade_id = models.CharField(
        _("trade ID"),
        max_length=36,
        blank=True,  # Not provided for various transaction types
        help_text=_(
            "A unique trade identifier; where transaction is registry-initiated a registry transaction ID "
            "will be provided."
        ),
    )

    transaction_type = models.IntegerField(
        _("transaction type"),
        choices=TYPE_CHOICES,
        help_text=_("The registry code for the transaction type processed."),
    )

    transaction_subtype = models.IntegerField(
        _("transaction subtype"),
        choices=SUBTYPE_CHOICES,
        help_text=_("The registry code for the transaction subtype processed."),
    )

    # This is typically calculated by price*quantity,
    # but for deposits and withdrawals it's the only quantitative value provided
    amount = models.DecimalField(
        _("amount"),
        decimal_places=6,
        max_digits=18,
        help_text=_("The total value of the transaction."),
    )

    client_id = models.CharField(
        _("registry client ID"),
        max_length=36,
        validators=[isdigit],
        help_text=_("The unique client identifier that was assigned by the registry."),
    )

    @classmethod
    def get_cash_balance_on_date(cls, account_id, at_date):
        transactions_to_date = cls.objects.filter(
            account_id=account_id, transaction_type__in=cls.CASH_TYPES, date__lte=at_date
        ).aggregate(models.Sum("amount"))["amount__sum"] or Decimal(0.00)

        cash_balance = Holdings.get_opening_cash_balance(account_id) or Decimal(0.00)
        return cash_balance + transactions_to_date

    @classmethod
    def get_trade_quantities_to_date(cls, account_id, date):

        traded_to_date = (
            cls.objects.filter(account_id=account_id, date__lt=date)
            .values("symbol")
            .exclude(symbol='')
            .annotate(quantity=Sum("quantity"))
        )

        # Convert keys to security IDs
        traded_to_date = {
            Security.objects.values_list("id", flat=True).get(
                symbol=transaction["symbol"]
            ): transaction["quantity"]
            for transaction in traded_to_date
        }

        return traded_to_date

    @classmethod
    def get_last_synced(cls, account_id):
        transactions = Transaction.objects.filter(account_id=account_id)
        return transactions.aggregate(Min("modified"))["modified__min"]

    def get_full_type(self):
        # Should this be ComissionGet or ComissionPay?
        if self.transaction_type == self.TYPE_CHOICES.ComissionGet:
            return f"{self.TYPE_CHOICES[self.transaction_type]}: {self.SUBTYPE_CHOICES[self.transaction_subtype]}"
        else:
            return self.TYPE_CHOICES[self.transaction_type]

    class Meta:
        verbose_name = _("transaction")
        verbose_name_plural = _("transactions")
