import pytest
from django.core.management import CommandError

from sharekiosk_backend.registry.management.commands.base import RegistryTaskCommand


class TestRegistryTaskCommand:
    class DummyRegistryCommand(RegistryTaskCommand):
        help = "Dummy help text."
        task = "dummy_task"

    def test_get_params_checks_if_broker_exists(self):
        command = self.DummyRegistryCommand()

        with pytest.raises(CommandError):
            command._get_params(broker_id=["INVALID"], account_id=None, max_days=None)

    def test_get_params_checks_if_account_exists(self):
        command = self.DummyRegistryCommand()

        with pytest.raises(CommandError):
            command._get_params(broker_id=None, account_id=["INVALID"], max_days=None)

    def test_get_params_defaults_to_empty_params(self):
        command = self.DummyRegistryCommand()
        params = command._get_params(broker_id=None, account_id=None, max_days=None)

        assert len(params) == 0
