from django.db import models
from django.utils.translation import ugettext_lazy as _
from model_utils import Choices

from atrade_backend.clients.models import Client, MarketOrder
from atrade_backend.core.fields import AuditedModelFieldTracker
from atrade_backend.core.models import AuditedModel
from atrade_backend.core.wtfix import fields
from atrade_backend.market.models import Security, FIXOrderMixin
from atrade_backend.clients.queries import MarketOrderQueryset


class ExecutionReport(FIXOrderMixin, AuditedModel):

    client_order = models.ForeignKey(
        MarketOrder,
        related_name="execution_reports",
        on_delete=models.PROTECT,
        help_text=_("Required. The market order that this execution report is for."),
    )

    client = models.ForeignKey(
        Client,
        related_name="execution_reports",
        on_delete=models.PROTECT,
        help_text=_("Required. The client that this execution report is for."),
    )

    security = models.ForeignKey(
        Security,
        related_name="execution_reports",
        on_delete=models.PROTECT,
        help_text=_("Required. The security that this execution report is for."),
    )

    execution_id = fields.FIXCharField(
        _("execution ID"),
        tag=17,
        max_length=50,
        null=True,
        blank=True,
        help_text=_("Execution ID assigned by the order management system."),
    )

    trade_report_id = fields.FIXCharField(
        _("trade report ID"),
        tag=571,
        db_index=True,
        max_length=50,
        null=True,
        blank=True,
        help_text=_("Unique trade identifier."),
    )

    history = fields.FIXTextField(
        _("order history"),
        tag=10037,
        null=True,
        blank=True,
        help_text=_("Proprietary order history string."),
    )

    def __str__(self):
        return self.client_order_id

    class Meta:
        verbose_name = _("market order execution report")
        verbose_name_plural = _("market order execution reports")
        unique_together = ("client_order", "order_id", "trade_report_id")

    objects = MarketOrderQueryset.as_manager()

    change_tracker = AuditedModelFieldTracker()


class Fees(AuditedModel):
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
        ("E", "VAT", _("VAT")),
        ("F", "stt", _("Securities transfer tax")),
        ("G", "settlement", _("Settlement fee")),
        ("H", "regulatory", _("Regulatory fee")),
    )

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

    @property
    def client_order(self):
        return self.execution_report.client_order

    def __str__(self):
        return self.execution_report.client_order_id

    class Meta:
        verbose_name = _("market fees")
        verbose_name_plural = _("market fees")
        unique_together = ("execution_report", "type")

    change_tracker = AuditedModelFieldTracker()
