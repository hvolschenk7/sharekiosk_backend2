from django.conf import settings
from django.contrib.contenttypes.models import ContentType
from django.contrib.sites.models import Site
from django.utils.encoding import force_text

from ...clients.models import Client
from ...clients.tests.factories import IndividualClientFactory
from ...comments.models import WorkflowComment


class TestWorkflowCommentQueryset:
    def test_for_model_class(self, logged_in_user):
        # Explicit SITE_ID takes precedence over request. This is also how
        # get_current_site operates.
        site_id = getattr(settings, "SITE_ID", None)

        comments = []
        for client in range(2):
            comments.append(
                WorkflowComment.log_workflow_comment(
                    logged_in_user, IndividualClientFactory.create(), "Client comment"
                )
            )

        comments_for_client_model = WorkflowComment.objects.for_model(Client)
        assert len(comments_for_client_model) == 2
        assert all([comment in comments_for_client_model for comment in comments])

    def test_for_model_instance(self, logged_in_user):
        # Explicit SITE_ID takes precedence over request. This is also how
        # get_current_site operates.
        site_id = getattr(settings, "SITE_ID", None)

        client = None
        comment = None
        for x in range(2):
            # Create two clients with a comment for each, remembering the last ones to be used later
            client = IndividualClientFactory.create()
            comment = WorkflowComment.log_workflow_comment(
                logged_in_user, client, "Client comment"
            )

        comments_for_client_model = WorkflowComment.objects.for_model(client)
        assert len(comments_for_client_model) == 1
        assert comment in comments_for_client_model

    def test_for_client(self, logged_in_user):

        # Explicit SITE_ID takes precedence over request. This is also how
        # get_current_site operates.
        site_id = getattr(settings, "SITE_ID", None)
        client = IndividualClientFactory.create()
        another_client = IndividualClientFactory.create()

        comments = []
        comments.append(
            WorkflowComment.log_workflow_comment(
                logged_in_user, client.user, "User comment"
            )
        )
        comments.append(
            WorkflowComment.log_workflow_comment(
                logged_in_user, client, "Client comment"
            )
        )
        comments.append(
            WorkflowComment.log_workflow_comment(
                logged_in_user, client.juristic_person, "Juristic person comment"
            )
        )
        comments.append(
            WorkflowComment.log_workflow_comment(
                logged_in_user, client.juristic_person.contact, "Contact comment"
            )
        )
        comments.append(
            WorkflowComment.log_workflow_comment(
                logged_in_user,
                client.juristic_person.residential_address,
                "Residential address comment",
            )
        )
        comments.append(
            WorkflowComment.log_workflow_comment(
                logged_in_user,
                client.juristic_person.postal_address,
                "Postal address comment",
            )
        )
        comments.append(
            WorkflowComment.log_workflow_comment(
                logged_in_user,
                client.juristic_person.bank_account,
                "Bank account comment",
            )
        )
        comments.append(
            WorkflowComment.log_workflow_comment(
                logged_in_user,
                client.juristic_person.contact.alternate_contact,
                "Alternate contact comment",
            )
        )

        comments.append(
            WorkflowComment.log_workflow_comment(
                logged_in_user, another_client.user, "Another user comment"
            )
        )

        comments_for_client = WorkflowComment.objects.for_client(client.id, site_id)
        assert len(comments_for_client) == 8
        assert all([comment in comments_for_client for comment in comments[:-1]])

    def test_for_client_site(self, logged_in_user):

        # Explicit SITE_ID takes precedence over request. This is also how
        # get_current_site operates.
        site_id = getattr(settings, "SITE_ID", None)
        client = IndividualClientFactory.create()

        comment = WorkflowComment.log_workflow_comment(
            logged_in_user, client, "Client comment"
        )

        another_site = Site(id=2, domain="test.nowhere.com", name="test")
        another_site.save()

        comment_for_another_site = WorkflowComment(
            content_type=ContentType.objects.get_for_model(client),
            object_pk=force_text(client.pk),
            site_id=another_site.id,
            user=logged_in_user,
            user_name=logged_in_user.get_full_name(),
            user_email=logged_in_user.email,
            comment="Client comment on another site",
        )
        comment_for_another_site.save()

        comments_for_client = WorkflowComment.objects.for_client(client.id, site_id)
        assert len(comments_for_client) == 1
        assert comment in comments_for_client
        assert comment_for_another_site not in comments_for_client
