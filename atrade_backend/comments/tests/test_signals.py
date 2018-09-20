from unittest import mock

import pytest
from django.db.models.signals import post_save

from ...comments.models import WorkflowComment
from ...clients.models import Client
from ...comments.signals import log_changes
from ...clients.tests.factories import IndividualClientFactory


@pytest.mark.django_db
def test_log_changes_does_not_log_create(logged_in_user, monkeypatch):
    with mock.patch(
        "atrade_backend.comments.signals.get_current_authenticated_user",
        return_value=logged_in_user,
    ):
        post_save.connect(log_changes, sender=Client)
        client = IndividualClientFactory.create()

        comments = WorkflowComment.objects.for_client(client.id)
        assert len(comments) == 0
        post_save.disconnect(log_changes, sender=Client)
        # assert comments.first().comment.startswith("Created new client")


@pytest.mark.django_db
def test_log_changes_does_not_log_modified(logged_in_user, monkeypatch):
    with mock.patch(
        "atrade_backend.comments.signals.get_current_authenticated_user",
        return_value=logged_in_user,
    ):
        post_save.connect(log_changes, sender=Client)
        client = IndividualClientFactory.create()

        client.save()  # Save client to generate a new 'modified' timestamp.

        comments = WorkflowComment.objects.for_client(client.id)
        assert len(comments) == 0
        post_save.disconnect(log_changes, sender=Client)


@pytest.mark.django_db
def test_log_changes_logs_field_changes(logged_in_user, monkeypatch):
    with mock.patch(
        "atrade_backend.comments.signals.get_current_authenticated_user",
        return_value=logged_in_user,
    ):
        post_save.connect(log_changes, sender=Client)
        client = IndividualClientFactory.create()

        client.broker_account_id = "1234567890"
        client.save()  # Save client to generate a new 'modified' timestamp.

        comments = WorkflowComment.objects.for_client(client.id)
        assert len(comments) == 1
        assert comments.first().comment.startswith("Modified")
        post_save.disconnect(log_changes, sender=Client)
