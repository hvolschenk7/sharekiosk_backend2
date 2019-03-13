from decimal import Decimal
from operator import itemgetter

from django_tables2 import tables, columns, A

from atrade_backend.core.html_views import HTMLTableView
from atrade_backend.core.utils import render_value
from atrade_backend.market.models import Security
from atrade_backend.registry.filters import TransactionFilter, HoldingsFilter
from .models import Holdings, Transaction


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


class HoldingsTable(tables.Table):

    account_id = columns.Column(
        verbose_name="Account ID",
        linkify=(
            "clients:account_id_redirect",
            {
                "account_id": A("account_id"),
                "view_name": "market_order_client_list",
            }
        )
    )
    symbol = columns.Column()
    balance = columns.Column()
    locked = columns.Column()
    available = columns.Column()
    modified = columns.DateColumn(verbose_name="Last Sync", format="D, N j, Y, G:i")

    class Meta:
        attrs = {"class": "table text-nowrap"}
        template_name = "django_tables2/bootstrap4-responsive-ajax-headings.html"

    @classmethod
    def prep_table_data(self, queryset):
        """
        Prepares the table data to be rendered on-screen. The registry API seems to include cash- and security-related
        fields for EVERY record irrespective of whether the particular holdings is for cash or shares.

        This method moves the field values to a generic 'available', 'locked' and 'balance' column instead to
        increase readability.
        :return: Table data for the SingleTableView with consolidated holdings information.
        """
        data = []
        account_ids = set()

        for holdings in queryset:
            if holdings.is_cash:
                field_name = "cash"
            else:
                field_name = "security"
            data.append(
                {
                    "account_id": holdings.account_id,
                    "symbol": holdings.symbol,
                    "balance": getattr(holdings, f"{field_name}_balance"),
                    "locked": getattr(holdings, f"locked_{field_name}"),
                    "available": getattr(holdings, f"available_{field_name}"),
                    "modified": holdings.modified,
                }
            )
            account_ids.add(holdings.account_id)
        if len(account_ids) == 1:
            # Viewing holdings for a single account: sort and move cash to bottom.
            return self._sort_table_data(data)
        else:
            return data

    @classmethod
    def _sort_table_data(cls, list_):
        """
        Sorts ths list by symbol, ensuring that cash values always appear at the end of the list.

        :param list_: The list of holdings table data to sort (e.g. as returned by get_table_data(self)).
        :return: A sorted list of dictionaries containing holdings information, with cash values at the end of the list.
        """
        if list_ is None or len(list_) == 0:
            # Nothing to do
            return []

        cash_value = None
        for i in range(len(list_)):
            # Find the cash value in the holdings table
            if list_[i]["symbol"] == Holdings.CASH_SYMBOL:
                cash_value = list_.pop(i)
                break

        new_list = sorted(list_, key=itemgetter("symbol"))
        if cash_value is not None:
            new_list.append(cash_value)

        return new_list

    def render_symbol(self, record, value):
        if value == Holdings.CASH_SYMBOL:
            return "Cash"

        # Must be a share
        try:
            security = Security.objects.get(symbol=value)
            return security.symbol
        except Security.DoesNotExist:
            return value

    def render_available(self, record, value):
        if not isinstance(value, Decimal):
            return value
        decimals = 0
        if record["symbol"] == Holdings.CASH_SYMBOL:
            decimals = 2

        return render_value(value, decimals=decimals)

    def render_locked(self, record, value):
        if not isinstance(value, Decimal):
            return value

        decimals = 0
        if record["symbol"] == Holdings.CASH_SYMBOL:
            decimals = 2

        return render_value(value, decimals=decimals)

    def render_balance(self, record, value):
        decimals = 0
        if record["symbol"] == Holdings.CASH_SYMBOL:
            decimals = 2

        return render_value(value, decimals=decimals)


class HoldingsHTMLTableView(RegistryHTMLTableView):
    permission_required = "holdings.view_holdings"

    table_class = HoldingsTable

    model = Holdings
    filterset_class = HoldingsFilter

    ordering = "-account_id"

    def get_table_data(self):
        self.table_data = HoldingsTable.prep_table_data(self.object_list)

        return super().get_table_data()


holdings_html_table_view = HoldingsHTMLTableView.as_view()


class TransactionsTable(tables.Table):

    account_id = columns.Column(
        verbose_name="Account ID",
        linkify=(
            "clients:account_id_redirect",
            {
                "account_id": A("account_id"),
                "view_name": "market_order_client_list",
            }
        )
    )
    trade_id = columns.Column(verbose_name="Trade ID")
    symbol = columns.Column()
    description = columns.Column()
    quantity = columns.Column()
    price = columns.Column()
    total = columns.Column()
    date = columns.DateColumn(verbose_name="Date", format="D, N j, Y")
    modified = columns.DateColumn(verbose_name="Last Sync", format="D, N j, Y, G:i")

    class Meta:
        attrs = {"class": "table text-nowrap"}
        template_name = "django_tables2/bootstrap4-responsive-ajax-headings.html"

    def render_symbol(self, record, value):
        if value == Transaction.CASH_SYMBOL:
            return "Cash"

        # Must be a share
        try:
            security = Security.objects.get(security_desc=value)
            return security.symbol
        except Security.DoesNotExist:
            return value

    def render_quantity(self, record, value):
        decimals = 0
        if record["symbol"] == Transaction.CASH_SYMBOL:
            decimals = 2

        return render_value(value, decimals=decimals)

    def render_price(self, record, value):
        return render_value(value)

    def render_total(self, record, value):
        return render_value(value)


class TransactionsHTMLTableView(RegistryHTMLTableView):
    permission_required = "transaction.view_transaction"

    table_class = TransactionsTable

    model = Transaction
    filterset_class = TransactionFilter

    ordering = ("-date", "-trade_id")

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
            if transaction.symbol == Transaction.CASH_SYMBOL:
                total = transaction.quantity
            else:
                total = transaction.quantity * transaction.price

            data.append(
                {
                    "account_id": transaction.account_id,
                    "trade_id": transaction.trade_id,
                    "symbol": transaction.symbol,
                    "transaction_type": Transaction.TYPE_CHOICES[
                        transaction.transaction_type
                    ],
                    "reporting_code": Transaction.REPORTING_CODE_CHOICES[
                        transaction.reporting_code
                    ],
                    "description": transaction.description,
                    "quantity": transaction.quantity,
                    "price": transaction.price,
                    "total": total,
                    "date": transaction.date,
                    "modified": transaction.modified,
                }
            )

        return data


transactions_html_table_view = TransactionsHTMLTableView.as_view()
