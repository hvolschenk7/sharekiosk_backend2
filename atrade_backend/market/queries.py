import datetime

from django.db import models
from django.db.models import Q


class SecurityQueryset(models.QuerySet):
    def get_symbols_for_ids(self, security_ids=None):

        if security_ids is None or len(security_ids) == 0:
            return self.values_list("id", "symbol").all()
        else:
            return self.values_list("id", "symbol").filter(id__in=security_ids)

    def get_ids_for_symbols(self, symbols=None):

        if symbols is None or len(symbols) == 0:
            return self.values_list("id", "symbol").all()
        else:
            return self.values_list("id", "symbol").filter(symbol__in=symbols)


class ExecutionReportQueryset(models.QuerySet):
    def filter_client_reports_by_date(
        self, client_id, start: datetime.datetime = None, end: datetime.datetime = None
    ):
        """
        Convenience method for filtering client reports.

        :param client_id: The client ID to filter by (faster than using account_id, which is not indexed)
        :param start: The start date to filter or None for from inception.
        :param end: End date for filter, or None for high date.

        :return: A Queryset meeting the above criteria, sorted by date.
        """
        from atrade_backend.clients.models import MarketOrder

        queries = [
            Q(client_id=client_id)
            & Q(
                status__in=[
                    MarketOrder.STATUS_CHOICES.filled,
                    MarketOrder.STATUS_CHOICES.partially_filled,
                ]
            )
        ]

        if start is not None:
            if end is not None:
                queries.append(Q(transact_time__range=(start, end)))

            else:
                queries.append(Q(transact_time__gte=start))

        elif end is not None:
            queries.append(Q(transact_time__lte=end))

        # Take one Q object from the list
        query = queries.pop()

        # 'and' the Q object with the ones remaining in the list
        for item in queries:
            query &= item

        return self.filter(query).order_by("-transact_time")
