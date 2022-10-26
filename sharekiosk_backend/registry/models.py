from allauth.account.adapter import get_adapter
from decimal import Decimal

from django.db import models
from django.db import models, transaction, connection as db_connection
from django.db.models import Sum, Q
from django.db.models.signals import post_save
from django.dispatch import receiver
from django.shortcuts import get_list_or_404
from django.utils.functional import cached_property
from django.utils.translation import ugettext_lazy as _
from model_utils import Choices
from model_utils.models import TimeStampedModel

from sharekiosk_backend.core import utils
from sharekiosk_backend.core.validators import isdigit
from ..prelist.models import PreListCommitment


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

    client = models.ForeignKey(
        "clients.Client",
        on_delete=models.PROTECT,
        related_name="accounts",
        help_text=_("The client that this account belongs to to."),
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
            self._get_locked_cash_unsynced_buys() - self._get_recently_inactive_buys_quantity_cash()
        )

    def _get_prelist_commitment_cash(self):
        commitments = PreListCommitment.objects.filter(
            account=self,
            payment_method=PreListCommitment.PAYMENT_METHOD_CHOICES.Balance
        )
        total = 0
        for comm in commitments:
            total += comm.get_total_price
        return abs(total)

    def get_balance_at_date(self, date):
        transactions_for_period = Transaction.objects.values(
            "type", "subtype", "amount"
        ).filter(account_id=self.id, date__gte=date)

        total_amount = Decimal(0.00)
        for transaction in transactions_for_period:
            if (
                Transaction.is_share_related(
                    transaction["type"], transaction["subtype"]
                )
                and not transaction["type"] == Transaction.TYPE_CHOICES.trade
            ):
                continue

            total_amount += transaction["amount"]

        return abs(self.balance - total_amount)

    def _get_locked_cash_unsynced_buys(self):
        """
        :return: The amount of cash that has been locked as part of new buy orders
        """
        from sharekiosk_backend.clients.models import MarketOrder

        unsynced_buys = MarketOrder.objects.filter(
            account_id=self.id, side=MarketOrder.SIDE_CHOICES.buy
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
            account_id=self.id,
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

    def save(
        self, force_insert=False, force_update=False, using=None, update_fields=None
    ):

        is_new = self._state.adding is True

        super().save(
            force_insert=force_insert,
            force_update=force_update,
            using=using,
            update_fields=update_fields,
        )

        if is_new:
            try:
                # Invalidate the cached 'account_id' of any Clients that we link to
                del self.client.account_id
            except AttributeError:
                # Property not set yet - ignore
                pass

    def __str__(self):
        return (
            f"{self.client.get_full_name()} "
            f"Cash - "
            f"{format(self.available, '.2f')} / "
            f"{format(self.locked, '.2f')} / "
            f"{format(self.balance, '.2f')}"
        )


class Position(TimeStampedModel):
    account = models.ForeignKey(
        Account,
        on_delete=models.PROTECT,
        related_name="positions",
        help_text=_("The account that this position is for."),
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

        constraints = [
            models.UniqueConstraint(
                fields=["account", "security_id"], name="unique position"
            )
        ]

    @property
    def broker_balance(self):
        # TODO: Also update broker balances based on trades?
        return self.balance

    @property
    def broker_available(self):
        return self.available - self.broker_locked

    @property
    def broker_locked(self):
        return (
            self._get_locked_shares_unsynced_sells()
            - self._get_recently_inactive_sells_quantity_shares()
        )

    @property
    def broker_encumbered(self):
        return (
            self._get_encumbrance_shares()
        )

    def get_balance_at_date(self, date):
        transactions_for_period = Transaction.objects.filter(
            account_id=self.account_id,
            security_id=self.security_id,
            date__gte=date,
            type__in=Transaction.SHARE_RELATED_TYPES,
        )

        trade_related_transactions = []
        for transaction in transactions_for_period:
            if Transaction.is_share_related(transaction.type, transaction.subtype):
                trade_related_transactions.append(transaction)

        transactions_for_period = sum(
            trade.quantity for trade in trade_related_transactions
        )

        return utils.round_decimal(
            abs(self.balance - transactions_for_period), decimals=0
        )

    def _get_locked_shares_unsynced_sells(self):
        """
        :return: The quantity of shares that have been locked as part of new sell orders.
        """
        from sharekiosk_backend.clients.models import MarketOrder

        unsynced_sells_quantity = MarketOrder.objects.filter(
            account_id=self.account_id,
            side=MarketOrder.SIDE_CHOICES.sell,
            security_id=self.security_id,
        )

        unsynced_sells_quantity = unsynced_sells_quantity.filter(
            Q(start_date__isnull=True) | Q(start_date__gte=self.last_update_time)
        ).aggregate(Sum("quantity"))["quantity__sum"] or Decimal(0.00)

        return unsynced_sells_quantity

    def _get_recently_inactive_sells_quantity_shares(self):
        """
        :return: The quantity of shares that can be released due to orders that have been cancelled since we last
        retrieved the positions from the registry.
        """
        from sharekiosk_backend.clients.models import MarketOrder

        inactive_sells = MarketOrder.objects.filter(
            account_id=self.account_id,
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

    def _get_encumbrance_shares(self):
        """
        :return: The quantity of shares that have been locked as encumbrances
        """
        from sharekiosk_backend.encumbrances.models import Encumbrance

        encumbrance_quantity = Encumbrance.objects.filter(
            account_id=self.account.client.client_id,
            security_id=self.security_id
        ).aggregate(Sum("quantity"))["quantity__sum"] or Decimal(0.00)

        return encumbrance_quantity

    def __str__(self):
        return (
            f"{self.symbol} - "
            f"{format(self.available, '.2f')} / "
            f"{format(self.locked, '.2f')} / "
            f"{format(self.balance, '.2f')}"
        )


class Transaction(TimeStampedModel):
    # This should be moved to the newer Django choices as soon as we upgrade to Django 3
    # https://docs.djangoproject.com/en/3.0/ref/models/fields/#choices

    TYPE_CHOICES = Choices(
        (1, "deposit", _("Deposit")),
        (2, "withdrawal", _("Withdrawal")),
        (3, "trade", _("Trade")),
        (4, "commission_pay", _("Commission Pay")),
        (5, "commission_get", _("Commission Get")),
        (6, "margin_call", _("Margin Call")),
        (7, "fee_pay", _("Fee Payment")),
        (8, "eod", _("EOD")),
        (9, "affiliate", _("Affiliate")),
        (10, "insurance", _("Insurance")),
        (11, "periodic_funding", _("Periodic Funding")),
        (12, "liquidation_phase", _("Liquidation Phase")),
        (13, "referral_income", _("Referral Income")),
        (14, "corporate_action", _("Corporate Action")),
        (15, "cash_transfer", _("Cash Transfer")),
        (16, "share_transfer", _("Share Transfer")),
        (17, "interest_pay", _("Interest Payment")),
        (18, "certificate_transfer", _("Certificate Transfer")),
        (19, "manual_position_change", _("Manual Position Change")),
        (20, "share_materialization", _("Share Materialization")),
        (21, "share_de_materialization", _("Share De-materialization")),
        (22, "corporate_action_dwt", _("DWT from Corporate Action")),
        (23, "initial_cash", _("Initial Cash")),
        (24, "initial_share", _("Initial Share")),
        (25, "deposit_share", _("Deposit Share")),
        (26, "withdrawal_share", _("Withdrawal Share")),
        (27, "fee_adjustment", _("Fee Adjustment")),
    )

    # Only applicable for TYPE_CHOICES.commission_pay and TYPE_CHOICES.commission_get
    COMMISSION_SUBTYPE_CHOICES = Choices(
        (0, "simple_commission", _("Simple Commission")),
        (2, "exchange_fee", _("Exchange Transaction Fee")),
        (5, "stt", _("Securities Transfer Tax")),
        (7, "broker_fee", _("Broker Fee")),
        (8, "vat", _("VAT")),
        (9, "ipl", _("Investor Protection Levy")),
        (10, "admin", _("Broker Administration Fee")),
    )

    # Only applicable for TYPE_CHOICES.interest_pay
    INTEREST_SUBTYPE_CHOICES = Choices(
        # Implicit: Subtype 0 is for a regular interest payment - no need for subtype qualifier
        (1, "interest_adj", _("Adjustment")),
    )

    # Only applicable for TYPE_CHOICES.deposit_share and TYPE_CHOICES.withdrawal_share
    SHARE_SUBTYPE_CHOICES = Choices(
        (0, "certificate", _("Certificate")),
        (1, "dematerialized", _("Dematerialized")),
    )

    # Only applicable for TYPE_CHOICES.corporate_action
    CORPORATE_ACTION_SUBTYPE_CHOICES = Choices(
        (0, "security_dividend", _("Security Dividend")),
        (1, "cash_dividend", _("Cash Dividend")),
        (2, "capital_repayment", _("Capital Repayment")),
        (3, "capitalisation_issue", _("Capitalisation Issue")),
        (4, "minority_offer", _("Minority Offer")),
        (5, "share_buy_back", _("Share Buy Back")),
        (6, "odd_lot_offer", _("Odd Lot Offer")),
        (7, "shares_for_cash", _("Specific Issue of Shares for Cash")),
        (8, "rights_offer", _("Rights Offer")),
        (9, "claw_back_offer", _("Claw Back Offer")),
        (10, "dividend_reinvestment_plan", _("Dividend ReInvestment Plan")),
        (11, "dividend_option", _("Dividend Option")),
    )

    SUBTYPE_COICES = {
        TYPE_CHOICES.commission_pay: COMMISSION_SUBTYPE_CHOICES,
        TYPE_CHOICES.commission_get: COMMISSION_SUBTYPE_CHOICES,
        TYPE_CHOICES.interest_pay: INTEREST_SUBTYPE_CHOICES,
        TYPE_CHOICES.deposit_share: SHARE_SUBTYPE_CHOICES,
        TYPE_CHOICES.corporate_action: CORPORATE_ACTION_SUBTYPE_CHOICES,
        TYPE_CHOICES.withdrawal_share: SHARE_SUBTYPE_CHOICES,
    }

    # Transaction types that affect share balances
    SHARE_RELATED_TYPES = {
        TYPE_CHOICES.trade: None,
        TYPE_CHOICES.share_transfer: None,
        TYPE_CHOICES.certificate_transfer: None,
        TYPE_CHOICES.manual_position_change: None,
        TYPE_CHOICES.share_materialization: None,
        TYPE_CHOICES.share_de_materialization: None,
        TYPE_CHOICES.initial_share: None,
        TYPE_CHOICES.deposit_share: None,
        TYPE_CHOICES.withdrawal_share: None,
        TYPE_CHOICES.corporate_action: [
            CORPORATE_ACTION_SUBTYPE_CHOICES.security_dividend,
            CORPORATE_ACTION_SUBTYPE_CHOICES.capitalisation_issue,
            CORPORATE_ACTION_SUBTYPE_CHOICES.minority_offer,
            CORPORATE_ACTION_SUBTYPE_CHOICES.share_buy_back,
            CORPORATE_ACTION_SUBTYPE_CHOICES.odd_lot_offer,
            CORPORATE_ACTION_SUBTYPE_CHOICES.shares_for_cash,
            CORPORATE_ACTION_SUBTYPE_CHOICES.rights_offer,
            CORPORATE_ACTION_SUBTYPE_CHOICES.claw_back_offer,
            CORPORATE_ACTION_SUBTYPE_CHOICES.dividend_reinvestment_plan,
            CORPORATE_ACTION_SUBTYPE_CHOICES.dividend_option,
        ],
    }

    account = models.ForeignKey(
        Account,
        on_delete=models.PROTECT,
        related_name="transactions",
        help_text=_("The account that this transaction is for."),
    )

    registry_id = models.CharField(
        _("registry ID"),
        max_length=36,
        db_index=True,
        unique=True,
        validators=[isdigit],
        help_text=_("The unique ID for this transaction assigned by the registry."),
    )

    broker_rep_id = models.CharField(
        _("registry broker representative ID"),
        max_length=36,
        blank=True,
        help_text=_(
            "The exchange-issued identifier of the broker representative associated with the transaction."
        ),
    )

    security_id = models.CharField(
        _("registry security ID"),
        max_length=36,
        blank=True,  # Not provided for various transaction types
        help_text=_("Unique security identifier assigned by the registry."),
    )

    symbol = models.CharField(
        _("symbol"),
        max_length=150,
        blank=True,  # Not provided for various transaction types
        help_text=_("Asset name."),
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
        db_index=True,
        blank=True,  # Not provided for various transaction types
        help_text=_(
            "A unique trade identifier; where transaction is registry-initiated a registry transaction ID "
            "will be provided."
        ),
    )

    type = models.SmallIntegerField(
        _("transaction type"),
        choices=TYPE_CHOICES,
        help_text=_("The registry code for the transaction type processed."),
    )

    subtype = models.SmallIntegerField(
        _("transaction subtype"),
        blank=True,
        null=True,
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

    def get_type_display(self) -> str:
        return self.get_description(self.type, self.subtype)

    @classmethod
    def get_description(cls, type_: int, subtype: int) -> str:
        if type_ in [
            cls.TYPE_CHOICES.commission_pay,
            cls.TYPE_CHOICES.commission_get,
            cls.TYPE_CHOICES.corporate_action,
        ]:
            # Only need to show subtype details
            return cls.SUBTYPE_COICES[type_][subtype]

        # Show type + subtype details (if available)
        description = cls.TYPE_CHOICES[type_]
        try:
            description += f" ({cls.SUBTYPE_COICES[type_][subtype]})"
        except KeyError:
            # No subtype defined - ignore
            pass

        return description

    # TODO Refactor this into a query on the Transaction object (e.g. Transaction.get_share_related_for_period)
    @classmethod
    def is_share_related(cls, type_: str, subtype: str):
        try:
            related_subtypes = cls.SHARE_RELATED_TYPES[type_]
            return related_subtypes is None or subtype in related_subtypes
        except KeyError:
            return False

    class Meta:
        verbose_name = _("transaction")
        verbose_name_plural = _("transactions")


@receiver(post_save, sender=Transaction)
def _send_email_notification_on_cash_trade_settlement(sender, instance, created, **kwargs):
    """
    A post save signal to send an email once a cash trade is settled.

    :param sender: Model
    :param instance: Last saved record
    :param created: Flag if the record was created
    :param kwargs:
    :return: None
    """
    if created:
        from ..clients.models import Client
        broker = db_connection.tenant
        last_created = Transaction.objects.values("account", "type", "amount", "trade_id",
                                                  "symbol", "date", "quantity").get(id=instance.id)
        # Check if the transaction is of type trade and check if the quantity is negative possibly indicating a sell
        # order.
        if last_created["type"] == Transaction.TYPE_CHOICES.trade and last_created["quantity"] < 0:
            if last_created["account"]:
                client = Client.objects.all().get(accounts=last_created["account"])
                # Get all transactions with similar trade id i.e, all other transactions cost
                transaction_cost = Decimal(0)
                if last_created["trade_id"]:
                    transactions = get_list_or_404(Transaction.objects.all().filter(trade_id=last_created["trade_id"]))
                else:
                    transactions = None
                if transactions is not None:
                    for transaction_ in transactions:
                        if transaction_.type != Transaction.TYPE_CHOICES.trade:
                            print(transaction_.amount)
                            transaction_cost += transaction_.amount
                else:
                    pass

            credited_amount = abs(last_created["amount"]) + transaction_cost

            ctx = {"broker": broker, "client": client, "credited_amount": credited_amount,
                   "transaction_cost": transaction_cost, "amount": last_created["amount"],
                   "transaction_date": last_created["date"]}
            print(ctx)
            email_template = "registry/email/new_trade_cash_settlement_notification"

            #get_adapter().send_mail(email_template, client.email, ctx)
