from django.utils.html import format_html
from django_tables2 import tables, columns, A, TemplateColumn

from atrade_backend.clients.filters import CashInstructionFilter
from atrade_backend.clients.models import CashInstruction
from atrade_backend.core import utils
from atrade_backend.core.html_views import HTMLTableView


class CashInstructionTable(tables.Table):
    name = columns.Column(
        verbose_name="Name",
        accessor=A("client"),
        order_by=(
            "juristic_person_individual.contact.first_name",
            "juristic_person_individual.contact.last_name",
            "juristic_person_company.contact.first_name",
            "juristic_person_company.contact.last_name",
            "juristic_person_trust.contact.first_name",
            "juristic_person_trust.contact.last_name",
        ),
        linkify=("clients:cash_instruction_client_list", [A("client.uuid")]),
    )

    status_message = columns.Column(verbose_name="Message", accessor="status_message")

    created_by = columns.Column(linkify=("users:detail", [A("created_by.uuid")]))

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
            "created_by",
            "modified",
            "approve",
            "cancel",
        )
        sequence = fields

        status_css_mappings = {
            CashInstruction.STATUS_CHOICES.new: "text-success icon-new' title='New'",
            CashInstruction.STATUS_CHOICES.pending: "text-warning icon-warning' title='Waiting for registry to process'",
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
            f"<span class='text-nowrap'><span class='mr-1 align-baseline icon {self._get_status_css_mapping(value)} "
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

    def get_filterset(self, filterset_class):
        """
        Returns an instance of the filterset to be used in this view.
        """
        kwargs = self.get_filterset_kwargs(filterset_class)

        filterset = filterset_class(**kwargs)
        filterset.filters["client_uuid"].to_field_name = "id"
        filterset.filters["client_uuid"].field_name = "client_id"

        return filterset


cash_instructions_html_table_view = CashInstructionHTMLTableView.as_view()
