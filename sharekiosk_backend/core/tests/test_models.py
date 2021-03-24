from unittest import mock

import pytest
import socket
from faker import Faker

from ..tests.factories import ConnectionStatusFactory
from ..models import ConnectionStatus
from ...clients.tests.factories import IndividualClientFactory

fake = Faker()


@pytest.fixture
def another_logged_in_user(client, django_user_model):
    # Need a local fixture here with a reference to a user in order to avoid pytest teardown issues
    # on the created_by and modified_by fields.
    username = fake.name()
    password = fake.word()
    user = django_user_model.objects.create_user(username=username, password=password)
    client.login(username=username, password=password)

    return user


class TestAuditedModel:
    @pytest.mark.django_db
    def test_created_by(self, logged_in_user):
        client = IndividualClientFactory.create()
        assert client.created_by == logged_in_user

    def test_modified_by(
        self, django_user_model, logged_in_user, another_logged_in_user, monkeypatch
    ):
        client = IndividualClientFactory.create()

        def get_current_authenticated_user():
            return another_logged_in_user

        monkeypatch.setattr(
            "sharekiosk_backend.core.fields.get_current_authenticated_user",
            get_current_authenticated_user,
        )
        client.client_id = "1234567890"
        client.save()

        assert client.created_by == logged_in_user
        assert client.modified_by == another_logged_in_user


class TestConnectionStatus:
    def test_get_status(self):
        with mock.patch(
            "sharekiosk_backend.core.models.utils.can_connect",
            return_value=(True, None),
        ):
            result, exception = ConnectionStatus._get_status("mock_ip", 80)
            assert result == ConnectionStatus.STATUS_CHOICES.online
            assert exception is None

    def test_get_status_timeout(self):
        with mock.patch(
            "sharekiosk_backend.core.models.utils.can_connect",
            return_value=(False, socket.timeout("timedout")),
        ):
            result, exception = ConnectionStatus._get_status("mock_ip", 80)
            assert result == ConnectionStatus.STATUS_CHOICES.timeout
            assert type(exception) is socket.timeout

    def test_get_status_offline(self):
        with mock.patch(
            "sharekiosk_backend.core.models.utils.can_connect",
            return_value=(False, ConnectionRefusedError("refused")),
        ):
            result, exception = ConnectionStatus._get_status("mock_ip", 80)
            assert result == ConnectionStatus.STATUS_CHOICES.offline
            assert type(exception) is ConnectionRefusedError

    def test_get_status_unknown_error(self):
        with pytest.raises(Exception):
            with mock.patch(
                "sharekiosk_backend.core.models.utils.can_connect",
                return_value=(False, Exception("unhandled exception")),
            ):
                ConnectionStatus._get_status("mock_ip", 80)

    def test_update_or_create_does_not_exist(self, request):
        with mock.patch(
            "sharekiosk_backend.core.models.utils.can_connect",
            return_value=(True, None),
        ):
            assert ConnectionStatus.objects.filter(host="mock_ip").exists() is False

            connection = ConnectionStatus.update_or_create("mock_ip", 80)
            request.addfinalizer(connection.delete)

            assert connection.status == ConnectionStatus.STATUS_CHOICES.online

    def test_update_or_create_refresh(self, request):
        with mock.patch(
            "sharekiosk_backend.core.models.utils.can_connect",
            return_value=(False, socket.timeout("timedout")),
        ):
            assert ConnectionStatus.objects.filter(host="mock_ip").exists() is False

            connection = ConnectionStatusFactory.create(
                host="mock_ip", port=80, status=ConnectionStatus.STATUS_CHOICES.online
            )
            ConnectionStatus.update_or_create("mock_ip", 80)

            assert ConnectionStatus.objects.filter(host="mock_ip").count() == 1
            request.addfinalizer(connection.delete)

            connection = ConnectionStatus.objects.get(host="mock_ip", port=80)

            assert connection.status == ConnectionStatus.STATUS_CHOICES.timeout
            assert connection.exception == "timedout"

    def test_update_or_create_status_changed(self, request):
        assert ConnectionStatus.objects.filter(host="mock_ip").exists() is False

        connection = ConnectionStatusFactory.create(
            host="mock_ip", port=80, status=ConnectionStatus.STATUS_CHOICES.online
        )
        ConnectionStatus.update_or_create(
            "mock_ip", 80, status=ConnectionStatus.STATUS_CHOICES.offline
        )

        assert ConnectionStatus.objects.filter(host="mock_ip").count() == 1
        request.addfinalizer(connection.delete)

        connection = ConnectionStatus.objects.get(host="mock_ip", port=80)

        assert connection.status == ConnectionStatus.STATUS_CHOICES.offline
        assert connection.exception is None
        assert connection.traceback is None
