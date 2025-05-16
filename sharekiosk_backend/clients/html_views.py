from django.urls import reverse
from django.utils.html import format_html
from django.utils.safestring import mark_safe
from django_tables2 import tables, columns, A, TemplateColumn
from django.utils.translation import gettext_lazy as _

from sharekiosk_backend.clients.filters import CashInstructionFilter, MarketOrderFilter
from sharekiosk_backend.clients.models import CashInstruction, MarketOrder
from sharekiosk_backend.core import utils
from sharekiosk_backend.core.html_views import HTMLTableView
from sharekiosk_backend.registry.models import Account

from ..filter import get_filtered_data

class CashInstructionTable(tables.Table):
    name = columns.Column(
        verbose_name=_("Client"),
        accessor=A("account__client__get_display_name"),
        order_by=(
            "juristic_person_individual__contact__first_name",
            "juristic_person_individual__contact__last_name",
            "juristic_person_company__contact__first_name",
            "juristic_person_company__contact__last_name",
            "juristic_person_trust__contact__first_name",
            "juristic_person_trust__contact__last_name",
        ),
        linkify=("clients:cash_instruction_client_list", [A("account__client__uuid")]),
    )

    reference = columns.Column(verbose_name=_("Ref #"), accessor="reference")

    status_message = columns.Column(
        verbose_name=_("Message"), accessor="status_message"
    )

    created_by = columns.Column(linkify=("users:detail", [A("created_by__uuid")]))

    modified = columns.DateColumn(format="D, N j, Y, G:i")

    approve = TemplateColumn(
        verbose_name="",
        template_name="clients/cash_instruction_approve_column.html",
        orderable=False,
        accessor="approve",
    )

    cancel = TemplateColumn(
        verbose_name="",
        template_name="clients/cash_instruction_cancel_column.html",
        orderable=False,
        accessor="cancel",
    )

    class Meta:
        model = CashInstruction
        fields = (
            "name",
            "status",
            "amount",
            "status_message",
            "reference",
            "created_by",
            "modified",
            "approve",
            "cancel",
        )
        sequence = fields

        status_css_mappings = {  # Used for displaying the status badges on screen.
            CashInstruction.STATUS_CHOICES.new: "text-success icon-new' title='New'",
            CashInstruction.STATUS_CHOICES.pending: "text-warning icon-warning' title='Waiting for "
            "registry to process'",
            CashInstruction.STATUS_CHOICES.processed: "text-warning icon-warning' title='Waiting for registry recon'",
            CashInstruction.STATUS_CHOICES.failed: "text-danger icon-warning' title='Failed!'",
        }

        attrs = {"class": "table text-nowrap"}
        template_name = "django_tables2/bootstrap4-responsive-ajax-headings.html"

    def _get_status_css_mapping(self, status):
        status_key = 1
        for choice in CashInstruction.STATUS_CHOICES:
            if status.lower() == choice[1].lower():
                status_key = choice[0]
                break

        return self.Meta.status_css_mappings.get(status_key, "")

    def render_status(self, value):
        return format_html(
            f"<span class='text-nowrap'><span class='mr-1 align-baseline icon {self._get_status_css_mapping(value)} '"
            f"data-toggle='tooltip'></span>{{}}</span>",
            value,
        )

    def render_amount(self, value):
        return utils.render_value(value)


class CashInstructionHTMLTableView(HTMLTableView):
    template_name_suffix = ""  # Don't use usual '_list' suffix.
    permission_required = "clients.view_cashinstruction"

    table_class = CashInstructionTable
    allow_empty = True

    model = CashInstruction
    queryset = CashInstruction.objects.all()
    filterset_class = CashInstructionFilter

    strict = False

    ordering = "-modified"


    def get_queryset(self):
        data = get_filtered_data(self.request.user, Account, CashInstruction)
        return data


    def get_filterset(self, filterset_class):
        kwargs = self.get_filterset_kwargs(filterset_class)

        filterset = filterset_class(**kwargs)
        filterset.filters["client_uuid"].to_field_name = "account__client_id"
        filterset.filters["client_uuid"].field_name = "account__client_id"

        return filterset


cash_instructions_html_table_view = CashInstructionHTMLTableView.as_view()


class MarketOrderTable(tables.Table):
    order_id = columns.Column(accessor=A("id"), verbose_name="Order ID")
    name = columns.Column(
        verbose_name=_("Name"),
        accessor=A("account__client__get_display_name"),
        order_by=(
            "juristic_person_individual__contact__first_name",
            "juristic_person_individual__contact__last_name",
            "juristic_person_company__contact__first_name",
            "juristic_person_company__contact__last_name",
            "juristic_person_trust__contact__first_name",
            "juristic_person_trust__contact__last_name",
        ),
        linkify=("clients:market_order_client_list", [A("account__client__uuid")]),
    )

    security = columns.Column(
        verbose_name=_("Security"),
        accessor=A("security__name"),
        order_by=A("security__name"),
    )

    quantity_filled = columns.Column(verbose_name=_("Filled"))

    quantity_remaining = columns.Column(verbose_name=_("Remaining"))

    # TODO: Will need to add the trade value estimate as an annotation on the queryset to enable sorting by this column.
    # See: https://django-tables2.readthedocs.io/en/latest/pages/ordering.html#table-order-foo-methods
    trade_value_estimate = columns.Column(verbose_name=_("Estimate"), orderable=False)

    status_text = columns.Column(verbose_name=_("Message"), accessor="status_text")

    created_by = columns.Column(linkify=("users:detail", [A("created_by__uuid")]))

    transact_time = columns.DateColumn(format="D, N j, Y, G:i")

    approve = TemplateColumn(
        verbose_name="",
        template_name="clients/market_order_approve_column.html",
        orderable=False,
        accessor="approve",
    )

    cancel = TemplateColumn(
        verbose_name="",
        template_name="clients/market_order_cancel_column.html",
        orderable=False,
        accessor="cancel",
    )

    class Meta:
        model = MarketOrder
        fields = (
            "order_id",
            "name",
            "status",
            "side",
            "security",
            "quantity",
            "quantity_filled",
            "quantity_remaining",
            "price",
            "trade_value_estimate",
            "status_text",
            "created_by",
            "transact_time",
            "approve",
            "cancel",
        )
        sequence = fields

        status_css_mappings = {  # Used for displaying the status badges on screen.
            MarketOrder.STATUS_CHOICES.booked: "text-success icon-new' title='New'",
            MarketOrder.STATUS_CHOICES.rejected: "text-danger icon-warning' title='Rejected!'",
            MarketOrder.STATUS_CHOICES.failed: "text-danger icon-warning' title='Failed!'",
        }

        attrs = {"class": "table text-nowrap"}
        template_name = "django_tables2/bootstrap4-responsive-ajax-headings.html"

    def _get_status_css_mapping(self, status):
        status_key = 1
        for choice in MarketOrder.STATUS_CHOICES:
            if status.lower() == choice[1].lower():
                status_key = choice[0]
                break

        return self.Meta.status_css_mappings.get(status_key, "")

    def render_order_id(self, record, value):
        order_id = record.order_id or "(Not assigned yet)"

        url = reverse("clients:market_order_detail", kwargs={"id": record.id})
        return mark_safe(f"<a href='{url}'>{order_id}</a>")

    def render_status(self, value):
        return format_html(
            f"<span class='text-nowrap'><span class='mr-1 align-baseline icon {self._get_status_css_mapping(value)} '"
            f"data-toggle='tooltip'></span>{{}}</span>",
            value,
        )

    def render_quantity(self, value):
        return utils.render_value(value, decimals=0)

    def render_quantity_filled(self, value):
        return utils.render_value(value, decimals=0)

    def render_quantity_remaining(self, value):
        return utils.render_value(value, decimals=0)

    def render_price(self, value):
        return utils.render_value(value)

    def render_trade_value_estimate(self, value):
        return utils.render_value(value)

    def render_transact_time(self, record, value):
        if value is None:
            value = (
                record.modified
            )  # Fall back to showing time of most recent change to order

        return value


class MarketOrderHTMLTableView(HTMLTableView):
    template_name_suffix = ""  # Don't use usual '_list' suffix.
    permission_required = "clients.view_marketorder"

    table_class = MarketOrderTable
    allow_empty = True

    model = MarketOrder
    queryset = MarketOrder.objects.all()
    filterset_class = MarketOrderFilter

    strict = False

    ordering = ("-transact_time", "-created")


    def get_queryset(self):
        data = get_filtered_data(self.request.user, Account, MarketOrder)
        return data

    def get_filterset(self, filterset_class):
        kwargs = self.get_filterset_kwargs(filterset_class)

        filterset = filterset_class(**kwargs)
        filterset.filters["client_uuid"].to_field_name = "account__client_id"
        filterset.filters["client_uuid"].field_name = "account__client_id"

        return filterset


market_orders_html_table_view = MarketOrderHTMLTableView.as_view()
