from collections import defaultdict
from decimal import Decimal

from django.db import models
from django.db.models import Sum
from django.utils.translation import gettext_lazy as _
from model_utils import Choices
from simple_history.models import HistoricalRecords

from sharekiosk_backend.clients.models import MarketOrder
from sharekiosk_backend.core import utils
from sharekiosk_backend.core.fields import AuditedModelFieldTracker
from sharekiosk_backend.core.models import AuditedModel
from sharekiosk_backend.core.wtfix import fields
from sharekiosk_backend.market.models import Security, FIXOrderBase, SystemUserModified
from sharekiosk_backend.market.queries import ExecutionReportQueryset
from sharekiosk_backend.registry.models import Account


class ExecutionReport(FIXOrderBase, AuditedModel, SystemUserModified):

    EXEC_TYPE_CHOICES = Choices(
        ("0", "new", _("New")),
        ("3", "done", _("Done for day")),
        ("4", "cancelled", _("Cancelled")),
        ("5", "replaced", _("Replaced")),
        ("6", "pending_cancel", _("Pending cancel")),
        ("7", "stopped", _("Stopped")),
        ("8", "rejected", _("Rejected")),
        ("9", "suspended", _("Suspended")),
        ("A", "pending_new", _("Pending new")),
        ("B", "calculated", _("Calculated")),
        ("c", "cleared", _("Trade cleared")),
        ("C", "expired", _("Expired")),
        ("D", "restated", _("Restated")),
        ("E", "pending_replace", _("Pending replace")),
        ("F", "trade", _("Trade (fill / partial fill)")),
        ("G", "trade_correct", _("Trade correction")),
        ("H", "trade_cancel", _("Trade cancel")),
        ("I", "order_status", _("Order status")),
    )

    client_order = models.ForeignKey(
        MarketOrder,
        related_name="execution_reports",
        on_delete=models.PROTECT,
        help_text=_("Required. The market order that this execution report is for."),
    )

    account = models.ForeignKey(
        Account,
        on_delete=models.PROTECT,
        related_name="execution_reports",
        help_text=_("Required. The account that this execution report is for."),
    )

    security = models.ForeignKey(
        Security,
        related_name="execution_reports",
        on_delete=models.PROTECT,
        help_text=_("Required. The security that this execution report is for."),
    )

    cl_ord_id = fields.FIXCharField(
        _("client order ID"),
        tag=11,
        max_length=36,  # Actual max length is now 24 characters. Longer length retained for backwards compatibility.
        db_index=True,
        editable=False,
        help_text=_("Required. Order identifier assigned by the client."),
    )

    execution_id = fields.FIXCharField(
        _("execution ID"),
        tag=17,
        max_length=50,
        null=True,
        blank=True,
        help_text=_("Execution ID assigned by the order management system."),
    )

    orig_cl_ord_id = fields.FIXCharField(
        _("original client order ID"),
        tag=41,
        max_length=36,  # Actual max length is now 24 characters. Longer length retained for backwards compatibility.
        db_index=True,
        editable=False,
        help_text=_("Required. Order identifier assigned by the client."),
    )

    exec_type = fields.FIXCharField(
        _("execution type"),
        tag=150,
        max_length=1,
        choices=EXEC_TYPE_CHOICES,
        default=EXEC_TYPE_CHOICES.new,
        help_text=_("Required. The order's current status."),
    )

    trade_report_id = fields.FIXCharField(
        _("trade report ID"),
        tag=571,
        db_index=True,
        max_length=50,
        blank=True,
        default="",
        help_text=_("Unique trade identifier."),
    )

    history = fields.FIXTextField(
        _("order history"),
        tag=10037,
        null=True,
        blank=True,
        help_text=_("Proprietary order history string."),
    )

    simple_history = HistoricalRecords(excluded_fields=("system_user_modified",))

    def __str__(self):
        return self.client_order_id

    class Meta:
        verbose_name = _("market order execution report")
        verbose_name_plural = _("market order execution reports")
        unique_together = ("client_order", "order_id", "trade_report_id")

    objects = ExecutionReportQueryset.as_manager()

    change_tracker = AuditedModelFieldTracker()

    @classmethod
    def vwap(cls, security_id, account_id):
        """
        Given a security and account ID, calculates the volume weighted average price per share (VWAP), including fees,
        that the client paid for each share.

        :param security_id: The ID of the security
        :param account_id: The Account ID
        :return: VWAP per share, inclusive of fees, in cents.
        """

        cleared_buys = ExecutionReport.objects.values_list(
            "id", "last_quantity", "last_price"
        ).cleared(
            account_id=account_id,
            side=ExecutionReport.SIDE_CHOICES.buy,
            security_id=security_id,
        )

        total_quantity = Decimal(0.00)
        total_cost = Decimal(0.00)

        for report_id, last_quantity, price in cleared_buys:
            total_quantity += last_quantity
            total_price = last_quantity * price
            fees = 0

            # Count the number of applicable fees, only execute the aggregate and sum if there are one or more applicable fees
            if Fee.objects.filter(execution_report_id=report_id).count() > 0:
                fees = (
                    Fee.objects.filter(execution_report_id=report_id).aggregate(
                        Sum("amount")
                    )["amount__sum"]
                    * 100
                )

            total_cost += total_price + fees

        return total_cost / total_quantity if total_quantity > 0.00 else Decimal(0.00)

    @classmethod
    def get_field_defaults_from_fieldmap(cls, fieldmap):
        """
        :param fieldmap: An Execution Report (MsgType=8) message.
        :return: A dictionary of fields for this market order with values set from message.
        """
        data = super().get_field_defaults_from_fieldmap(fieldmap)

        # Add foreign key to 'account_id'
        data["account_id"] = fieldmap.Account

        return data


class Fee(AuditedModel, SystemUserModified):
    TYPE_CHOICES = Choices(
        ("1", "regulator", _("Regulatory")),
        ("2", "tax", _("Tax")),
        ("3", "commission", _("Local commission")),
        ("4", "exchange", _("Exchange fees")),
        ("5", "stamp", _("Stamp")),
        ("6", "levy", _("Levy")),
        ("7", "other", _("Other")),
        ("8", "markup", _("Markup")),
        ("9", "consumption_tax", _("Consumption tax")),
        ("A", "brokerage", _("Brokerage fee")),
        ("B", "fsb", _("FSB fee")),
        ("C", "ipl", _("Investor protection levy")),
        ("D", "cds", _("CDS fee")),
        ("E", "vat", _("VAT")),
        ("F", "stt", _("Securities transfer tax")),
        ("G", "settlement", _("Settlement fee")),
        ("H", "regulatory", _("Regulatory fee")),
        ("S", "strate", _("Strate fee")),
    )

    TYPE_CHOICES_IDENTIFIERS = {v: k for k, v in TYPE_CHOICES._identifier_map.items()}

    execution_report = models.ForeignKey(
        ExecutionReport,
        related_name="fees",
        on_delete=models.PROTECT,
        help_text=_("Required. The execution report that these fees are linked to."),
    )

    amount = fields.FIXDecimalField(
        _("amount"),
        tag=137,
        max_digits=20,
        decimal_places=4,
        help_text=_("Required. The fee amount (cents)."),
    )

    type = fields.FIXCharField(
        _("fee type"),
        tag=139,
        max_length=1,
        choices=TYPE_CHOICES,
        help_text=_("Required. The type of fee levied."),
    )

    history = HistoricalRecords(excluded_fields=("system_user_modified",))

    def __str__(self):
        return f"{self.type}: {self.amount}"

    class Meta:
        verbose_name = _("market fees")
        verbose_name_plural = _("market fees")
        unique_together = ("execution_report", "type")

    change_tracker = AuditedModelFieldTracker()

    @classmethod
    def get_fee_breakdown(cls, report_id):
        """
        Get the fee breakdown for all fees associated with the given execution report

        :param report_id: an ExecutionReport ID
        :return: A dictionary containing each fee, the fee description, and the total amount of all fees.
        """
        order_fees = Fee.objects.values("type", "amount").filter(
            execution_report_id=report_id
        )

        fee_breakdown = {}
        total_fees = Decimal(0.00)

        for fee in order_fees:
            fee_type = Fee.TYPE_CHOICES[fee["type"]]
            fee_type_identifier = Fee.TYPE_CHOICES_IDENTIFIERS[fee["type"]]
            fee_breakdown[fee_type_identifier] = (fee_type, fee["amount"])
            total_fees += fee["amount"]

        if total_fees == Decimal(0.00):
            raise LookupError(f"No fees found for execution report ID {report_id}.")

        fee_breakdown["total"] = ("Total fees", utils.round_decimal(total_fees))

        return fee_breakdown

    @classmethod
    def get_aggregate_fees(cls, ids):
        """
        Given a set of ExecutionReport IDs, aggregate fees grouped by MarketOrder ID.

        :param ids: A mapping of ExecutionReport.ids and ExecutionReport.client_order_ids to include in the aggregation.
        :return: A dictionary of MarketOrder IDs containing the aggregated fees for that order.
        """
        contract_fees = defaultdict(dict)

        for id_ in ids:
            try:
                fee_breakdown = cls.get_fee_breakdown(id_["id"])
                aggregate_fees = contract_fees[id_["client_order_id"]]
            except LookupError:
                # No fees available - skip this execution report (might be for a new / cancelled order)
                continue

            for k, v in fee_breakdown.items():
                try:
                    aggregate_fees[k] = (
                        aggregate_fees[k][0],
                        aggregate_fees[k][1] + v[1],
                    )

                except KeyError:
                    aggregate_fees[k] = v
                    continue

        return contract_fees
