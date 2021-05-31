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
    def cleared(
        self,
        *,
        account_id: str = None,
        side: str = None,
        security_id: str = None,
        start: datetime.datetime = None,
        end: datetime.datetime = None,
    ):
        """
        Convenience method for filtering ExecutionReports for 'completed' legs of a trade:
            1. the trade has cleared
            2. it is in a filled or partially filled state

        :param account_id: The account ID to filter by
        :param side: Buy / sell side
        :param security_id: The ID of the Security
        :param start: The start date to filter or None for from inception.
        :param end: End date for filter, or None for high date.

        :return: A Queryset meeting the above criteria, sorted by date.
        """

        from sharekiosk_backend.market.models_import_conflicts import ExecutionReport

        queries = [
            Q(
                status__in=[
                    ExecutionReport.STATUS_CHOICES.filled,
                    ExecutionReport.STATUS_CHOICES.partially_filled,
                ]
            )
            & Q(
                exec_type__in=[
                    # The exchange can send any of the following types when a message is 'cleared'
                    ExecutionReport.EXEC_TYPE_CHOICES.cleared,
                    ExecutionReport.EXEC_TYPE_CHOICES.trade,
                    ExecutionReport.EXEC_TYPE_CHOICES.trade_cancel,
                ]
            )
        ]

        if account_id is not None:
            queries.append(Q(account_id=account_id))

        if side is not None:
            queries.append(Q(side=side))

        if security_id is not None:
            queries.append(Q(security_id=security_id))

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
