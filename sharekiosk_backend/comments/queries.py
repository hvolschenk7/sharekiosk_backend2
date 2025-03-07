from django.contrib.contenttypes.models import ContentType
from django.db import models
from django.db.models import Q
from django.utils.encoding import force_str as force_text
from django.utils.encoding import smart_str as smart_text

from sharekiosk_backend.clients.models import CashInstruction, Document, MarketOrder


class WorkflowCommentQueryset(models.QuerySet):
    """
    Based on django-contrib-comments CommentManager. Allows for finding all of the comments that are linked
    to the related objects of a particular client object.
    """

    def for_model(self, model):
        """
        QuerySet for all comments for a particular model (either an instance or
        a class).
        """
        ct = ContentType.objects.get_for_model(model)
        qs = self.filter(content_type=ct)
        if isinstance(model, models.Model):
            qs = qs.filter(object_pk=force_text(model._get_pk_val()))
        return qs

    def for_client(self, client_id, site_id=None):
        """
        Get all comments for the given client, as well as all comments of objects related to that client.

        :param client_id: The unique id of the client to retrieve the comments for.
        :param site_id: the Django site id that the comments relate to.
        :return: Queryset containing the relevant comments, ordered by date created.
        """
        from ..clients.models import Client

        client = Client.objects.select_related().get(pk=client_id)

        queries = [
            Q(
                content_type=ContentType.objects.get_for_model(client.user),
                object_pk=smart_text(client.user.pk),
            ),
            Q(
                content_type=ContentType.objects.get_for_model(client),
                object_pk=smart_text(client_id),
            ),
            Q(
                content_type=ContentType.objects.get_for_model(client.juristic_person),
                object_pk=smart_text(client.juristic_person.pk),
            ),
            Q(
                content_type=ContentType.objects.get_for_model(
                    client.juristic_person.contact
                ),
                object_pk=smart_text(client.juristic_person.contact.pk),
            ),
            Q(
                content_type=ContentType.objects.get_for_model(
                    client.juristic_person.residential_address
                ),
                object_pk=smart_text(client.juristic_person.residential_address.pk),
            ),
            Q(
                content_type=ContentType.objects.get_for_model(
                    client.juristic_person.postal_address
                ),
                object_pk=smart_text(client.juristic_person.postal_address.pk),
            ),
            Q(
                content_type=ContentType.objects.get_for_model(
                    client.juristic_person.bank_account
                ),
                object_pk=smart_text(client.juristic_person.bank_account.pk),
            ),
            Q(
                content_type=ContentType.objects.get_for_model(Document),
                object_pk__in=[
                    smart_text(document.pk)
                    for document in client.juristic_person.documents.all()
                ],
            ),
        ]

        if client.account:
            queries.append(
                Q(
                    content_type=ContentType.objects.get_for_model(CashInstruction),
                    object_pk__in=[
                        smart_text(instruction.pk)
                        for instruction in client.account.instructions.all()
                    ],
                ),
            )
            queries.append(
                Q(
                    content_type=ContentType.objects.get_for_model(MarketOrder),
                    object_pk__in=[
                        smart_text(order.pk)
                        for order in client.account.orders.all()
                    ],
                ),
            )

        if client.juristic_person.contact.alternate_contact is not None:
            queries.append(
                Q(
                    content_type=ContentType.objects.get_for_model(
                        client.juristic_person.contact.alternate_contact
                    ),
                    object_pk=smart_text(
                        client.juristic_person.contact.alternate_contact.pk
                    ),
                )
            )

        # Take one Q object from the list
        query = queries.pop()

        # 'or' the Q object with the ones remaining in the list
        for item in queries:
            query |= item

        qs = self.filter(query)

        if site_id is not None:
            qs = qs.filter(site__pk=site_id)

        return qs.order_by("-created")
