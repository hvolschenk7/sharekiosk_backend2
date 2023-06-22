from decimal import Decimal

from django_tables2 import tables, columns, A

from sharekiosk_backend.core.html_views import HTMLTableView
from sharekiosk_backend.core.utils import render_value
from sharekiosk_backend.market.models import Security
from sharekiosk_backend.registry.filters import TransactionFilter, RegistryFilter
from .models import Transaction, Account, Position

from ..filter import get_filtered_data


class RegistryHTMLTableView(HTMLTableView):
    template_name_suffix = ""  # Don't use usual '_list' suffix.
    permission_required = None

    table_class = None
    allow_empty = True

    model = None
    filterset_class = None

    strict = False

    def get_filterset(self, filterset_class):
        """
        Returns an instance of the filterset to be used in this view.
        """
        kwargs = self.get_filterset_kwargs(filterset_class)

        filterset = filterset_class(**kwargs)
        filterset.filters["client_uuid"].to_field_name = "account_id"
        filterset.filters["client_uuid"].field_name = "account_id"

        return filterset


class AccountTable(tables.Table):

    account_id = columns.Column(
        verbose_name="Account ID",
        linkify=(
            "clients:account_id_redirect",
            {"account_id": A("account_id"), "view_name": "market_order_client_list"},
        ),
    )
    balance = columns.Column()
    locked = columns.Column()
    available = columns.Column()
    modified = columns.DateColumn(verbose_name="Last Sync", format="D, N j, Y, G:i")

    class Meta:
        attrs = {"class": "table text-nowrap"}
        template_name = "django_tables2/bootstrap4-responsive-ajax-headings.html"

    @classmethod
    def prep_table_data(cls, queryset):
        """
        Prepares the table data to be rendered on-screen.

        :return: Table data for the SingleTableView with consolidated holdings information.
        """
        data = []

        for account in queryset:
            data.append(
                {
                    "account_id": account.id,
                    "balance": getattr(account, "balance"),
                    "locked": getattr(account, "locked"),
                    "available": getattr(account, "available"),
                    "modified": account.modified,
                }
            )

        return data

    def render_available(self, record, value):
        if not isinstance(value, Decimal):
            return value

        return render_value(value, decimals=2)

    def render_locked(self, record, value):
        if not isinstance(value, Decimal):
            return value

        return render_value(value, decimals=2)

    def render_balance(self, record, value):
        if not isinstance(value, Decimal):
            return value

        return render_value(value, decimals=2)


class PositionTable(tables.Table):
    account_id = columns.Column(
        verbose_name="Account ID",
        linkify=(
            "clients:account_id_redirect",
            {"account_id": A("account_id"), "view_name": "market_order_client_list"},
        ),
    )
    symbol = columns.Column()
    balance = columns.Column()
    locked = columns.Column()
    encumbered = columns.Column()
    available = columns.Column()
    modified = columns.DateColumn(verbose_name="Last Sync", format="D, N j, Y, G:i")

    class Meta:
        attrs = {"class": "table text-nowrap"}
        template_name = "django_tables2/bootstrap4-responsive-ajax-headings.html"

    @classmethod
    def prep_table_data(cls, queryset):
        """
        Prepares the table data to be rendered on-screen.

        :return: Table data for the SingleTableView with consolidated holdings information.
        """
        data = []

        for position in queryset:
            data.append(
                {
                    "account_id": position.account_id,
                    "symbol": position.symbol,
                    "balance": getattr(position, "balance"),
                    "locked": getattr(position, "locked"),
                    "encumbered": position.broker_encumbered,
                    "available": position.broker_available,
                    "modified": position.modified,
                }
            )

        return data

    def render_available(self, record, value):
        if not isinstance(value, Decimal):
            return value

        return render_value(value, decimals=0)

    def render_locked(self, record, value):
        if not isinstance(value, Decimal):
            return value

        return render_value(value, decimals=0)

    def render_encumbered(self, record, value):
        if not isinstance(value, Decimal):
            return value

        return render_value(value, decimals=0)

    def render_balance(self, record, value):
        if not isinstance(value, Decimal):
            return value

        return render_value(value, decimals=0)


class AccountHTMLTableView(RegistryHTMLTableView):
    permission_required = "registry.view_account"

    table_class = AccountTable

    model = Account
    filterset_class = RegistryFilter

    ordering = "id"

    def get_filterset(self, filterset_class):
        """
        Returns an instance of the filterset to be used in this view.
        """
        kwargs = self.get_filterset_kwargs(filterset_class)

        filterset = filterset_class(**kwargs)
        filterset.filters["client_uuid"].to_field_name = "id"
        filterset.filters["client_uuid"].field_name = "id"

        return filterset

    def get_queryset(self):
        data = get_filtered_data(self.request.user, Account)
        return data

    def get_table_data(self):
        self.table_data = AccountTable.prep_table_data(self.object_list)
        return super().get_table_data()


account_html_table_view = AccountHTMLTableView.as_view()


class PositionHTMLTableView(RegistryHTMLTableView):
    permission_required = "registry.view_position"

    table_class = PositionTable

    model = Position
    filterset_class = RegistryFilter

    ordering = ("account_id", "symbol")


    def get_queryset(self):
        ordering_fields = ("account_id", "symbol")
        data = get_filtered_data(self.request.user, Account, Position, ordering_fields)
        return data


    def get_table_data(self):
        self.table_data = PositionTable.prep_table_data(self.object_list)

        return super().get_table_data()


position_html_table_view = PositionHTMLTableView.as_view()


class TransactionsTable(tables.Table):

    account_id = columns.Column(
        verbose_name="Account ID",
        linkify=(
            "clients:account_id_redirect",
            {"account_id": A("account_id"), "view_name": "market_order_client_list"},
        ),
    )
    trade_id = columns.Column(verbose_name="Trade ID")
    symbol = columns.Column()
    type = columns.Column(verbose_name="Type")
    quantity = columns.Column()
    price = columns.Column()
    total = columns.Column()
    date = columns.DateColumn(verbose_name="Date", format="D, N j, Y")
    modified = columns.DateColumn(verbose_name="Last Sync", format="D, N j, Y, G:i")

    class Meta:
        attrs = {"class": "table text-nowrap"}
        template_name = "django_tables2/bootstrap4-responsive-ajax-headings.html"

    def render_symbol(self, record, value):
        # Must be a share
        try:
            security = Security.objects.get(security_desc=value)
            return security.symbol
        except Security.DoesNotExist:
            return value

    def render_quantity(self, record, value):
        return render_value(value, decimals=0)

    def render_price(self, record, value):
        return render_value(value)

    def render_total(self, record, value):
        return render_value(value)


class TransactionsHTMLTableView(RegistryHTMLTableView):
    permission_required = "registry.view_transaction"

    table_class = TransactionsTable

    model = Transaction
    filterset_class = TransactionFilter

    ordering = ("-date", "-trade_id")


    def get_queryset(self):
        order_fields = ("-date", "-trade_id")
        data = get_filtered_data(self.request.user, Account, Transaction, order_fields)
        return data

    def get_table_data(self):
        """
        Prepares the table data to be rendered on-screen. The registry API seems to include cash- and security-related
        fields for EVERY record irrespective of whether the particular holdings is for cash or shares.

        This method moves the field values to a generic 'available', 'locked' and 'balance' column instead to
        increase readability.
        :return: Table data for the SingleTableView with consolidated holdings information.
        """
        data = []
        for transaction in self.object_list:
            total = transaction.amount

            data.append(
                {
                    "account_id": transaction.account_id,
                    "trade_id": transaction.trade_id,
                    "symbol": transaction.symbol,
                    "type": transaction.get_type_display(),
                    "quantity": transaction.quantity,
                    "price": transaction.price,
                    "total": total,
                    "date": transaction.date,
                    "modified": transaction.modified,
                }
            )

        return data


transactions_html_table_view = TransactionsHTMLTableView.as_view()
