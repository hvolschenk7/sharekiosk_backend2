from django.db import models
from django.utils.translation import ugettext_lazy as _
from atrade_backend.clients.models import Client, MarketOrder
from atrade_backend.core.fields import AuditedModelFieldTracker
from atrade_backend.core.models import AuditedModel
from atrade_backend.core.wtfix import fields
from atrade_backend.market.models import Security, FIXOrderMixin
from atrade_backend.market.queries import MarketOrderQueryset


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
        db_index=True,
        max_length=50,
        null=True,
        blank=True,
        help_text=_("Execution ID assigned by the order management system."),
    )

    quantity_filled = fields.FIXDecimalField(
        _("quantity_filled"),
        tag=14,
        null=True,
        blank=True,
        max_digits=20,
        decimal_places=4,
        help_text=_("Total quantity filled."),
    )

    quantity_remaining = fields.FIXDecimalField(
        _("quantity remaining"),
        tag=151,
        null=True,
        blank=True,
        max_digits=20,
        decimal_places=4,
        help_text=_("Number of unfilled shares that are still open for execution."),
    )

    status = fields.FIXCharField(
        _("status"),
        tag=39,
        max_length=1,
        choices=FIXOrderMixin.STATUS_CHOICES,
        default=FIXOrderMixin.STATUS_CHOICES.new,
        help_text=_("Required. The order's current status."),
    )

    status_text = fields.FIXCharField(
        _("status text"),
        tag=58,
        max_length=64,
        null=True,
        blank=True,
        help_text=_("Description or reason for the current status."),
    )

    history = fields.FIXCharField(
        _("order history"),
        tag=10037,
        max_length=150,
        null=True,
        blank=True,
        help_text=_("Proprietary order history string."),
    )

    class Meta:
        verbose_name = _("market order execution report")
        verbose_name_plural = _("market order execution reports")
        unique_together = ("client_order", "order_id", "execution_id")

    objects = MarketOrderQueryset.as_manager()

    change_tracker = AuditedModelFieldTracker()
