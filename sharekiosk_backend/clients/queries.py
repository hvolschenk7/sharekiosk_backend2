import logging
from datetime import datetime
from decimal import Decimal

from django.contrib.contenttypes.models import ContentType
from django.db import models
from django.db.models import Q, Sum
from django.utils import timezone
from django.utils.encoding import force_text

from sharekiosk_backend.core import utils
from sharekiosk_backend.registry.models import Transaction, Holdings


logger = logging.getLogger(__name__)


class ClientQueryset(models.QuerySet):
    def fica_compliant(self):
        return self.filter(
            Q(juristic_person_individual__fica_compliant=True)
            | Q(juristic_person_company__fica_compliant=True)
            | Q(juristic_person_trust__fica_compliant=True)
        )

    def not_fica_compliant(self):
        return self.filter(
            Q(juristic_person_individual__fica_compliant=False)
            | Q(juristic_person_company__fica_compliant=False)
            | Q(juristic_person_trust__fica_compliant=False)
        )

    def get_account_id(self, id_):
        return self.values_list("account_id", flat=True).get(id=id_)


class CashInstructionQueryset(models.QuerySet):
    def new(self):
        from sharekiosk_backend.clients.models import CashInstruction

        return self.filter(status=CashInstruction.STATUS_CHOICES.new)

    def in_processing(self):
        from sharekiosk_backend.clients.models import CashInstruction

        return self.filter(
            Q(status=CashInstruction.STATUS_CHOICES.pending)
            | Q(status=CashInstruction.STATUS_CHOICES.processed)
        )

    def processed(self):
        from sharekiosk_backend.clients.models import CashInstruction

        return self.filter(status=CashInstruction.STATUS_CHOICES.processed)

    def unreconciled_balance(self, client_id):
        return self.unreconciled_deposits(client_id) + self.unreconciled_withdrawals(
            client_id
        )

    def unreconciled_deposits(self, client_id):
        """
        Provides the total amount of un-reconciled deposits for a Client.

        :param client_id: The client to calculate the total for.
        :return: All 'pending' cash instructions that can affect the cash balance. Only two types of instructions
        fall into this category: instructions that have either

        (1) not been processed by the registry yet (i.e. 'new' or 'pending' - cash instruction registry API not
        yet invoked), or

        (2) instructions that have been processed by the registry put have not yet been reconciled against
        the Client's transaction history (e.g. the 'GetTransactions' API call has not been made yet.
        """
        from sharekiosk_backend.clients.models import CashInstruction

        deposits = self.filter(
            Q(client=client_id)
            & Q(instruction_type=CashInstruction.TYPE_CHOICES.deposit)
            & (
                Q(status=CashInstruction.STATUS_CHOICES.new)
                | Q(status=CashInstruction.STATUS_CHOICES.pending)
                | Q(status=CashInstruction.STATUS_CHOICES.processed)
            )
        ).aggregate(Sum("amount"))["amount__sum"]

        if deposits is None:
            deposits = Decimal(0.00)

        return deposits

    def unreconciled_withdrawals(self, client_id):
        """
        Provides the total amount of un-reconciled withdrawals for a Client.

        :param client_id: The client to calculate the total for.
        :return: All 'pending' cash instructions that can affect the cash balance. Only two types of instructions
        fall into this category, namely instructions that have either:

        (1) not been processed by the registry yet (i.e. 'new' or 'pending' - cash instruction registry API not
        yet invoked), or

        (2) instructions that have been processed by the registry put have not yet been reconciled against
        the Client's transaction history (e.g. the 'GetTransactions' API call has not been made yet.
        """
        from sharekiosk_backend.clients.models import CashInstruction

        withdrawals = self.filter(
            Q(client_id=client_id)
            & Q(instruction_type=CashInstruction.TYPE_CHOICES.withdraw)
            & (
                Q(status=CashInstruction.STATUS_CHOICES.new)
                | Q(status=CashInstruction.STATUS_CHOICES.pending)
                | Q(status=CashInstruction.STATUS_CHOICES.processed)
            )
        ).aggregate(Sum("amount"))["amount__sum"]

        if withdrawals is None:
            withdrawals = Decimal(0.00)

        return withdrawals

    def recon_cash_instructions(self):
        """
        Try to reconcile cash instructions that have already been processed against the registry transaction log.

        """
        from sharekiosk_backend.clients.models import CashInstruction

        reconciled_instructions = []

        for instruction in self.filter(
            status=CashInstruction.STATUS_CHOICES.processed, matched_transaction_id=None
        ).order_by(
            "modified"
        ):  # All unmatched transactions that have been processed by registry, most recent first
            logger.info(f"Doing recon on {instruction}")
            # TODO: It is possible that multiple transactions, for the same amount, could be matched below.
            earliest_recon_dt = datetime.combine(
                instruction.created, datetime.min.time()
            )
            amount = utils.round_decimal(instruction.amount)

            logger.info(f"Recon date is {earliest_recon_dt}.")

            transactions = (
                Transaction.objects.values_list(
                    "id", "trade_id", "description", "quantity", "matched_instruction"
                )
                .filter(
                    account_id=instruction.client.account_id,
                    date__gte=earliest_recon_dt,
                    symbol=Transaction.CASH_SYMBOL,
                    transaction_type=instruction.instruction_type,
                    # quantity=instruction.amount,
                    # matched_instruction=None,  # Not yet reconciled against other instructions
                )
                .order_by("date")
            )

            if transactions is not None:
                logger.info(f"found transactions: {list(transactions.all())}")
                for (
                    id_,
                    trade_id,
                    description,
                    quantity,
                    matched_instruction,
                ) in transactions:

                    if (
                        matched_instruction is not None
                        or utils.round_decimal(quantity) != amount
                        or not all(
                            text in description.lower()
                            for text in ["deposit", "withdrawal"]
                        )
                    ):
                        # Transaction is either (a) already matched or (b) does not have same amount or (c) not
                        # a deposit / withdrawal - skip
                        logger.info(f"Not a match {id_}")
                        continue

                    logger.info(
                        f"Match found! {id_}, {trade_id}, {description}, {quantity}, {matched_instruction}"
                    )

                    # instruction.status = CashInstruction.STATUS_CHOICES.reconciled
                    # instruction.status_message = f"Reconciled with trade ID {trade_id}"
                    # instruction.matched_transaction_id = id_
                    # instruction.save()

            reconciled_instructions.append(instruction)

        return reconciled_instructions


class DocumentTypeQueryset(models.QuerySet):
    def _apply_filter_string(self, doc_types, juristic_person):

        filtered_doc_types = []

        for doc_type in doc_types:
            if doc_type.filter_string is not None and len(doc_type.filter_string) > 0:
                filters = doc_type.filter_string.split(",")
                for filter_ in filters:
                    values = filter_.split("=")
                    if len(values) == 1:
                        # Existence and not None check
                        if (
                            getattr(juristic_person, values[0].strip(), None)
                            is not None
                        ):
                            filtered_doc_types.append(doc_type)
                            break
                    elif len(values) == 2:
                        key, value = values[0].strip(), values[1].strip().lower()
                        instance_value = getattr(juristic_person, key, None)
                        if (
                            instance_value is not None
                            and force_text(instance_value).strip().lower() == value
                        ):
                            filtered_doc_types.append(doc_type)
                            break
                    else:
                        raise ValueError(f"Could not parse filter string '{filter_}'")
            else:
                filtered_doc_types.append(doc_type)

        return filtered_doc_types

    def get_document_types(self, juristic_person):
        content_type = ContentType.objects.get_for_model(type(juristic_person))

        all_doc_types = self.filter(
            Q(juristic_person_type=content_type) | Q(juristic_person_type__exact=None)
        )

        return self._apply_filter_string(all_doc_types, juristic_person)


class MarketOrderQueryset(models.QuerySet):
    def booked(self):
        from sharekiosk_backend.clients.models import MarketOrder

        return self.filter(status=MarketOrder.STATUS_CHOICES.booked)

    def pending(self):
        from sharekiosk_backend.clients.models import MarketOrder

        return self.filter(status=MarketOrder.STATUS_CHOICES.pending)

    def in_processing(self):
        from sharekiosk_backend.clients.models import MarketOrder

        return self.filter(
            Q(status=MarketOrder.STATUS_CHOICES.pending)
            | Q(status=MarketOrder.STATUS_CHOICES.submitted)
        )

    def failed(self):
        from sharekiosk_backend.clients.models import MarketOrder

        return self.filter(status=MarketOrder.STATUS_CHOICES.failed)

    def filter_client_orders_by_status_and_date(
        self, client_id, status=None, start: datetime = None, end: datetime = None
    ):
        """
        Convenience method for filtering client orders.

        :param client_id: The client ID to filter by (faster than using account_id, which is not indexed)
        :param status: The MarketOrder.STATUS_CHOICES status to sort by.
        :param start: The start date to filter or None for from inception.
        :param end: End date for filter, or None for high date.

        :return: A Queryset meeting the above criteria, sorted by date.
        """
        queries = [Q(client_id=client_id)]

        if status is not None:
            queries.append(Q(status=status))

        if start is not None:
            if end is not None:
                queries.append(Q(start_date__range=(start, end)))

            else:
                queries.append(Q(start_date__gte=start))

        elif end is not None:
            queries.append(Q(start_date__lte=end))

        # Take one Q object from the list
        query = queries.pop()

        # 'and' the Q object with the ones remaining in the list
        for item in queries:
            query &= item

        return self.filter(query).order_by("-start_date")

    def _datetime_more_recent_than_previous_sync(self, attribute, **kwargs):
        """
        Find all MarketOrders for the provided client, side, and security IDs that for which the given datetime
        attribute is later than the previous sync with the registry.

        Useful for finding orders that were created, or that has experienced some trading activity, since the
        last registry sync.

        The approach for filtering the MarketOrders is:

            1.) Start with a shortlist of candidate MarketOrders, defined as orders that have not reached their
                expiration date yet.

            2.) Determine if the datetime attribute is more recent than the last registry sync, (i.e.
            MarketOrder.<attribute> >= Holdings.last_update_time)

        :param attribute: The name of the attribute to check. Must be of type 'datetime'.
        :param kwargs: Any additional keyword arguments to be passed to the filter.
        :return: A list of qualifying MarketOrders.
        """
        kwargs["expire_date__gte"] = timezone.now().date()  # Today

        orders_not_expired = self.select_related("client", "security").filter(**kwargs)

        more_recent_orders = []
        for order in orders_not_expired:

            if order.order_id is None:
                # Optimization: order not submitted to market yet - cannot have been synced before
                more_recent_orders.append(order)
                continue

            try:
                last_update_time = Holdings.objects.values_list(
                    "last_update_time", flat=True
                ).get(account_id=order.client.account_id, symbol=order.security.symbol)

                if getattr(order, attribute, last_update_time) >= last_update_time:
                    # Also include the order if the attribute does not exist
                    more_recent_orders.append(order.id)

            except Holdings.DoesNotExist:
                # New order that does not exist in holdings yet, or does not have a transact time yet
                more_recent_orders.append(order.id)

        return orders_not_expired.filter(id__in=more_recent_orders)

    def new_since_previous_sync(self, **kwargs):
        return self._datetime_more_recent_than_previous_sync(
            attribute="created", **kwargs
        )

    def touched_since_previous_sync(self, **kwargs):
        return self._datetime_more_recent_than_previous_sync(
            attribute="transact_time", **kwargs
        )
