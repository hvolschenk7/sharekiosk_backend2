from operator import itemgetter

from django.http import Http404
from django.shortcuts import get_object_or_404
from django.template import Context
from django.views.generic.list import BaseListView
from django_tables2 import SingleTableMixin, tables, columns
from django.utils.translation import ugettext_lazy as _

from atrade_backend.clients.models import Client
from atrade_backend.core import utils
from atrade_backend.core.html_views import HTMLFragmentView
from .models import Holdings, Transaction


class HoldingsTable(tables.Table):
    class Meta:
        attrs = {"class": "table text-nowrap"}

    account_id = columns.Column(verbose_name="Account ID")
    symbol = columns.Column()
    available = columns.Column()
    locked = columns.Column()
    balance = columns.Column()
    last_update_time = columns.DateColumn(
        verbose_name="Last Synced", format="D, N j, Y, G:i"
    )


class HoldingsTableHTMLView(HTMLFragmentView, SingleTableMixin, BaseListView):
    template_name_suffix = ""  # Don't use usual '_list' suffix.
    permission_required = "holdings.view_holdings"

    model = Holdings
    table_class = HoldingsTable

    ordering = "-last_update_time"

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

    def get_table_data(self):
        """
        Prepares the table data to be rendered on-screen. The registry API seems to include cash- and security-related
        fields for EVERY record irrespective of whether the particular holdings is for cash or shares.

        This method moves the field values to a generic 'available', 'locked' and 'balance' column instead to
        increase readability.
        :return: Table data for the SingleTableView with consolidated holdings information.
        """
        data = []
        account_ids = set()

        for holdings in self.object_list:
            if holdings.is_cash:
                field_name = "cash"
            else:
                field_name = "security"
            data.append(
                {
                    "account_id": holdings.account_id,
                    "symbol": holdings.symbol,
                    "available": getattr(holdings, f"available_{field_name}"),
                    "locked": getattr(holdings, f"locked_{field_name}"),
                    "balance": getattr(holdings, f"{field_name}_balance"),
                    "last_update_time": holdings.last_update_time,
                }
            )
            account_ids.add(holdings.account_id)
        if len(account_ids) == 1:
            # Viewing holdings for a single account: sort and move cash to bottom.
            return self._sort_table_data(data)
        else:
            return data

    def _get_html_fragment(self, request, *args, **kwargs):
        uuid = kwargs.get("uuid", None)

        if uuid is not None:
            client = get_object_or_404(Client, uuid=uuid)

            if client.account_id is None or len(client.account_id) == 0:
                self.success = False
                self.message = f"Cannot retrieve holdings. Client '{client}' does not yet have a registry " \
                               f"account ID assigned."
                return None

            self.queryset = self.model.objects.filter(account_id=client.account_id)

        self.object_list = self.get_queryset()
        allow_empty = self.get_allow_empty()

        if not allow_empty:
            # When pagination is enabled and object_list is a queryset,
            # it's better to do a cheap query than to load the un-paginated
            # queryset in memory.
            if self.get_paginate_by(self.object_list) is not None and hasattr(
                self.object_list, "exists"
            ):
                is_empty = not self.object_list.exists()
            else:
                is_empty = not self.object_list
            if is_empty:
                raise Http404(
                    _("Empty list and '%(class_name)s.allow_empty' is False.")
                    % {"class_name": self.__class__.__name__}
                )
        context = self.get_context_data()
        fragment = utils.get_django_tables2_html(Context(dict_=context), request)
        self.success = True
        return fragment

    def get(self, request, *args, **kwargs):
        self.allow_empty = False  # Raise exception if table is empty.
        self.html_fragment = self._get_html_fragment(request, *args, **kwargs)
        return self.get_result(self.success, self.message, self.html_fragment)


holdings_table_view = HoldingsTableHTMLView.as_view()


class TransactionsTable(tables.Table):
    class Meta:
        attrs = {"class": "table text-nowrap"}

    account_id = columns.Column(verbose_name="Account ID")
    trade_id = columns.Column(verbose_name="Trade ID")
    symbol = columns.Column()
    transaction_type = columns.Column()
    reporting_code = columns.Column()
    description = columns.Column()
    date = columns.DateColumn(
        verbose_name="Transaction Date", format="D, N j, Y, G:i"
    )
    quantity = columns.Column()
    price = columns.Column()
    last_update_time = columns.DateColumn(
        verbose_name="Last Updated", format="D, N j, Y, G:i"
    )


class TransactionsTableHTMLView(HTMLFragmentView, SingleTableMixin, BaseListView):
    template_name_suffix = ""  # Don't use usual '_list' suffix.
    permission_required = "transaction.view_transaction"

    model = Transaction
    table_class = TransactionsTable

    ordering = "-date"

    def get_table_data(self):
        """
        Prepares the table data to be rendered on-screen. The registry API seems to include cash- and security-related
        fields for EVERY record irrespective of whether the particular holdings is for cash or shares.

        This method moves the field values to a generic 'available', 'locked' and 'balance' column instead to
        increase readability.
        :return: Table data for the SingleTableView with consolidated holdings information.
        """
        data = []
        account_ids = set()

        for transaction in self.object_list:
            data.append(
                {
                    "account_id": transaction.account_id,
                    "trade_id": transaction.trade_id,
                    "symbol": transaction.symbol,
                    "transaction_type": Transaction.TYPE_CHOICES[transaction.transaction_type],
                    "reporting_code": Transaction.REPORTING_CODE_CHOICES.__getattr__(transaction.reporting_code),
                    "description": transaction.description,
                    "quantity": transaction.quantity,
                    "price": transaction.price,
                    "date": transaction.date,
                    "last_update_time": transaction.last_update_time,
                }
            )
            account_ids.add(transaction.account_id)

        return data

    def _get_html_fragment(self, request, *args, **kwargs):
        uuid = kwargs.get("uuid", None)

        if uuid is not None:
            client = get_object_or_404(Client, uuid=uuid)

            if client.account_id is None or len(client.account_id) == 0:
                self.success = False
                self.message = f"Cannot retrieve transactions. Client '{client}' does not yet have a registry " \
                               f"account ID assigned."
                return None

            self.queryset = self.model.objects.filter(account_id=client.account_id)

        self.object_list = self.get_queryset()
        allow_empty = self.get_allow_empty()

        if not allow_empty:
            # When pagination is enabled and object_list is a queryset,
            # it's better to do a cheap query than to load the un-paginated
            # queryset in memory.
            if self.get_paginate_by(self.object_list) is not None and hasattr(
                self.object_list, "exists"
            ):
                is_empty = not self.object_list.exists()
            else:
                is_empty = not self.object_list
            if is_empty:
                raise Http404(
                    _("Empty list and '%(class_name)s.allow_empty' is False.")
                    % {"class_name": self.__class__.__name__}
                )
        context = self.get_context_data()
        fragment = utils.get_django_tables2_html(Context(dict_=context), request)
        self.success = True
        return fragment

    def get(self, request, *args, **kwargs):
        self.allow_empty = False  # Raise exception if table is empty.
        self.html_fragment = self._get_html_fragment(request, *args, **kwargs)
        return self.get_result(self.success, self.message, self.html_fragment)


transactions_table_view = TransactionsTableHTMLView.as_view()
