import datetime
from decimal import Decimal

from django.contrib.contenttypes.models import ContentType
from django.db import models
from django.db.models import Q, Sum
from django.utils import timezone
from django.utils.encoding import force_text

from atrade_backend.registry.models import Transaction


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


class CashInstructionQueryset(models.QuerySet):
    def new(self):
        from atrade_backend.clients.models import CashInstruction

        return self.filter(status=CashInstruction.STATUS_CHOICES.new)

    def in_processing(self):
        from atrade_backend.clients.models import CashInstruction

        return self.filter(
            Q(status=CashInstruction.STATUS_CHOICES.pending)
            | Q(status=CashInstruction.STATUS_CHOICES.processed)
        )

    def processed(self):
        from atrade_backend.clients.models import CashInstruction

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
        from atrade_backend.clients.models import CashInstruction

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
        from atrade_backend.clients.models import CashInstruction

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
        from atrade_backend.clients.models import CashInstruction

        reconciled_instructions = []

        for instruction in self.processed().all():
            try:
                # TODO: It is possible that multiple transactions, for the same amount, could be matched below.
                # False matches should only occur if multiple cash instructions for the same amount is submitted on the
                # same day. Since these transactions will be identical for all practical purposes it should not matter
                # in which order the transactions are matched?
                id_, trade_id = Transaction.objects.get_values("id", "trade_id").get(
                    account_id=instruction.client.account_id,
                    date__lte=instruction.created,
                    transaction_type=instruction.instruction_type,
                    quantity=instruction.amount,
                    matched_instruction=None,  # Not yet reconciled against other instructions
                )
            except Transaction.DoesNotExist:
                # No match found, continue
                continue

            instruction.status = CashInstruction.STATUS_CHOICES.reconciled
            instruction.status_message = f"Reconciled with trade ID {trade_id}"
            instruction.matched_transaction_id = id_
            instruction.save()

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
        from atrade_backend.clients.models import MarketOrder

        return self.filter(status=MarketOrder.STATUS_CHOICES.booked)

    def pending(self):
        from atrade_backend.clients.models import MarketOrder

        return self.filter(status=MarketOrder.STATUS_CHOICES.pending)

    def in_processing(self):
        from atrade_backend.clients.models import MarketOrder

        return self.filter(
            Q(status=MarketOrder.STATUS_CHOICES.pending)
            | Q(status=MarketOrder.STATUS_CHOICES.submitted)
        )

    def weighted_average_price(self, client_id, security_id):
        """
        :return: The weighted average price in Rands
        """
        from atrade_backend.clients.models import MarketOrder

        orders = (
            self.values_list("order_id", "average_price", "quantity_filled")
            .filter(
                client=client_id,
                security_id=security_id,
                side=MarketOrder.SIDE_CHOICES.buy,
            )
            .exclude(
                Q(status=MarketOrder.STATUS_CHOICES.replaced)
                | Q(average_price=None)
                | Q(quantity_filled=None)
            )
        )

        total_quantity = Decimal(0.00)
        total_price = Decimal(0.00)

        for order_id, average_price, quantity_filled in orders:
            if order_id:  # Only consider orders that have been submitted to the market.
                total_quantity += quantity_filled
                total_price += quantity_filled * average_price

        return total_price / total_quantity if total_quantity > 0.00 else Decimal(0.00)

    def get_client_orders(
        self,
        client_id,
        status=None,
        start: datetime.datetime = None,
        end: datetime.datetime = None,
    ):
        queries = [Q(client_id=client_id)]

        if status is not None:
            queries.append(Q(status=status))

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

    def unsettled_orders(self, client_id, side):
        """
        Find all MarketOrders for the provided client and side that have not been settled yet.

        Unsettled or 'open' orders are ones that:

            1.) were not cancelled before the were submitted to the market (i.e. status != 'cancelled_pre_submit'); and

            2.) the order's 'expire_date' has not been reached yet.

        :param client_id: The client to retrieve the orders for.
        :return: All 'unsettled' orders that can affect the Client's cash and securities balances.
        """
        from atrade_backend.clients.models import MarketOrder

        today = timezone.now().date()

        open_orders = self.filter(
            client_id=client_id, side=side, expire_date__gte=today
        ).exclude(status=MarketOrder.STATUS_CHOICES.cancelled_pre_submit)

        return open_orders

    def unsettled_orders_quantity_remaining(self, client_id, side, cash=True):
        """
        Calculate the quantity remaining (either cash or shares), after all transactions that have already
        settled one ore more legs of the order have been taken into account.

        The approach for calculating the quantity is as follows:

            1.) look up registry Transactions with the same order_id / trade_id as the open MarketOrder(s); and

            2.) add up all of the quantities in each matching Transaction; then

            3.) deduct the Transaction sub-total from the total quantity for the MarketOrder.

        The final calculations differ slighlty depending on whether we are accounting for cash or shares:

            a.) If cash=True, then the quantity will be:

                MarketOrder.estimate - cash used to fill each leg of the order

            b.) If cash=False, then the quantity of shares that should still be locked will be calculated as:

                MarketOrder.quantity - quantity of each transaction (representing a separate leg of the trade).

        :param client_id: The client to retrieve the orders for.
        :param side: Whether to find unsettled 'Buy' or 'Sell' side orders.
        :param cash: Whether the quantity being calculated is remaining cash or unsettled shares.

        :return: A dictionary of {MarketOrder.id: unsettled quantity}.
        """
        from atrade_backend.clients.models import Client

        account_id = Client.objects.values_list("account_id", flat=True).get(
            id=client_id
        )

        open_orders = self.unsettled_orders(client_id, side)

        unsettled_balances = {}

        if cash is True:
            for open_order in open_orders:
                cash_movement = Transaction.objects.filter(
                    account_id=account_id,
                    trade_id=open_order.order_id,
                    symbol=Transaction.CASH_SYMBOL,
                ).aggregate(Sum("quantity"))["quantity__sum"]

                cash_movement = abs(cash_movement) if cash_movement is not None else Decimal(0.00)

                unsettled_balances[open_order.id] = open_order.estimate - cash_movement
        else:
            for open_order in open_orders:
                filled = (
                    Transaction.objects.filter(
                        account_id=account_id, trade_id=open_order.order_id
                    )
                    .exclude(security_id=Transaction.CASH_ID)
                    .aggregate(Sum("quantity"))["quantity__sum"]
                )

                if filled is None:
                    filled = Decimal(0.00)

                unsettled_balances[open_order.id] = open_order.quantity - filled

        return unsettled_balances
