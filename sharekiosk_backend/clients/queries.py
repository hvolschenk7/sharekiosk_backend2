from datetime import datetime
from decimal import Decimal

from django.contrib.contenttypes.models import ContentType
from django.db import models
from django.db.models import Q, Sum
from django.utils import timezone
from django.utils.encoding import force_str as force_text

from sharekiosk_backend.registry.models import Account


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


class ContactQueryset(models.QuerySet):
    def get_is_staff_user_contacts(self, is_staff: bool = False) -> models.QuerySet:
        from sharekiosk_backend.clients.models import Client

        individual_ids = set()
        company_ids = set()
        trust_ids = set()

        for (
            client_id,
            individual_id,
            company_id,
            trust_id,
        ) in Client.objects.values_list(
            "id",
            "juristic_person_individual_id",
            "juristic_person_company_id",
            "juristic_person_trust_id",
        ).filter(
            user__is_staff=is_staff
        ):
            if individual_id:
                individual_ids.add(individual_id)
            elif company_id:
                company_ids.add(company_id)
            elif trust_id:
                trust_ids.add(trust_id)
            else:
                raise ValueError(
                    f"No juristic person linked to Client ID '{client_id}'!"
                )

        return self.filter(
            Q(individual__id__in=individual_ids)
            | Q(company__id__in=company_ids)
            | Q(trust__id__in=trust_ids)
        )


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

    def unreconciled_balance(self, account_id):
        if not account_id:
            return Decimal(0.00)

        return self.unreconciled_deposits(account_id) + self.unreconciled_withdrawals(
            account_id
        )

    def unreconciled_deposits(self, account_id):
        """
        Provides the total amount of un-reconciled deposits for a Client.

        :param account_id: The Account to calculate the total for.
        :return: All 'pending' cash instructions that can affect the cash balance. Only two types of instructions
        fall into this category: instructions that have either

        (1) not been processed by the registry yet (i.e. 'new' or 'pending' - cash instruction registry API not
        yet invoked), or

        (2) instructions that have been processed by the registry put have not yet been reconciled against
        the Client's transaction history (e.g. the 'GetAccTransactions' API call has not been made yet.
        """
        from sharekiosk_backend.clients.models import CashInstruction

        if not account_id:
            return Decimal(0.00)

        last_update_time = Account.objects.values_list(
            "last_update_time", flat=True
        ).get(id=account_id)

        deposits = self.filter(
            account_id=account_id, type=CashInstruction.TYPE_CHOICES.deposit
        )

        un_processed_deposits = deposits.filter(
            Q(status=CashInstruction.STATUS_CHOICES.new)
            | Q(status=CashInstruction.STATUS_CHOICES.pending)
        ).aggregate(Sum("amount"))["amount__sum"] or Decimal(0.00)

        un_processed_deposits += (
            deposits.filter(
                status=CashInstruction.STATUS_CHOICES.processed,
                modified__gte=last_update_time,
            ).aggregate(Sum("amount"))["amount__sum"]
            or Decimal(0.00)
        )

        return un_processed_deposits

    def unreconciled_withdrawals(self, account_id):
        """
        Provides the total amount of un-reconciled withdrawals for a Client.

        :param account_id: The Account to calculate the total for.
        :return: All 'pending' cash instructions that can affect the cash balance. Only two types of instructions
        fall into this category, namely instructions that have either:

        (1) not been processed by the registry yet (i.e. 'new' or 'pending' - cash instruction registry API not
        yet invoked), or

        (2) instructions that have been processed by the registry put have not yet been reconciled against
        the Client's transaction history (e.g. the 'GetAccTransactions' API call has not been made yet.
        """
        from sharekiosk_backend.clients.models import CashInstruction

        if not account_id:
            return Decimal(0.00)

        last_update_time = Account.objects.values_list(
            "last_update_time", flat=True
        ).get(id=account_id)

        withdrawals = self.filter(
            account_id=account_id, type=CashInstruction.TYPE_CHOICES.withdraw
        )

        # All withdrawals that have not been submitted to the exchange yet
        un_processed_withdrawals = withdrawals.filter(
            Q(status=CashInstruction.STATUS_CHOICES.new)
            | Q(status=CashInstruction.STATUS_CHOICES.pending)
        ).aggregate(Sum("amount"))["amount__sum"] or Decimal(0.00)

        # Withdrawals that have been submitted since the last sync with the registry.
        un_processed_withdrawals += (
            withdrawals.filter(
                status=CashInstruction.STATUS_CHOICES.processed,
                modified__gte=last_update_time,
            ).aggregate(Sum("amount"))["amount__sum"]
            or Decimal(0.00)
        )

        return un_processed_withdrawals


class CashWithdrawalInstructionQueryset(models.QuerySet):
    def new(self):
        from sharekiosk_backend.clients.models import CashInstruction

        new_withdrawals = CashInstruction.objects.new()

        return self.filter(cash_withdrawal_instruction__id__in=new_withdrawals)

    def processed(self):
        from sharekiosk_backend.clients.models import CashInstruction

        processed_withdrawals = CashInstruction.objects.processed()

        return self.filter(cash_withdrawal_instruction__id__in=processed_withdrawals)

    def reconciled(self):
        from sharekiosk_backend.clients.models import CashInstruction

        reconciled_withdrawals = CashInstruction.objects.filter(
            status=CashInstruction.STATUS_CHOICES.reconciled,
            type=CashInstruction.TYPE_CHOICES.withdraw
        )

        return self.filter(cash_withdrawal_instruction__id__in=reconciled_withdrawals)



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
        self, account_id: str, status=None, start: datetime = None, end: datetime = None
    ):
        """
        Convenience method for filtering client orders.

        :param account_id: The Account ID to filter by.
        :param status: The MarketOrder.STATUS_CHOICES status to sort by.
        :param start: The start date to filter or None for from inception.
        :param end: End date for filter, or None for high date.

        :return: A Queryset meeting the above criteria, sorted by date.
        """

        if not account_id:
            return self.none()

        queries = [Q(account_id=account_id)]

        if status is not None:
            queries.append(Q(status=status))

        if start is not None:
            if end is not None:
                queries.append(
                    Q(created__range=(start, end)) | Q(start_date__range=(start, end))
                )

            else:
                queries.append(Q(created__gte=start) | Q(start_date__gte=start))

        elif end is not None:
            queries.append(Q(created__lte=end) | Q(start_date__lte=end))

        # Take one Q object from the list
        query = queries.pop()

        # 'and' the Q object with the ones remaining in the list
        for item in queries:
            query &= item

        return self.filter(query).order_by("-created", "-start_date")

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
            MarketOrder.<attribute> >= Position.last_update_time)

        :param attribute: The name of the attribute to check. Must be of type 'datetime'.
        :param kwargs: Any additional keyword arguments to be passed to the filter.
        :return: A list of qualifying MarketOrders.
        """
        from sharekiosk_backend.registry.models import Position

        kwargs["expire_date__gte"] = timezone.now().date()  # Today

        orders_not_expired = self.select_related("account", "security").filter(**kwargs)

        more_recent_orders = []
        for order in orders_not_expired:

            if order.order_id is None:
                # Optimization: order not submitted to market yet - cannot have been synced before
                more_recent_orders.append(order)
                continue

            try:
                last_update_time = Position.objects.values_list(
                    "last_update_time", flat=True
                ).get(account_id=order.account_id, symbol=order.security.symbol)

                if getattr(order, attribute, last_update_time) >= last_update_time:
                    # Also include the order if the attribute does not exist
                    more_recent_orders.append(order.id)

            except Position.DoesNotExist:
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
