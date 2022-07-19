from .factories import IndividualEncumbranceFactory

from sharekiosk_backend.clients.tests.factories import IndividualClientFactory
from sharekiosk_backend.registry.tests.factories import AccountFactory


class TestEncumbranceModel:
    def test_client_id_and_account_id(self):
        individual_client = IndividualClientFactory.create()
        encumbrance = IndividualEncumbranceFactory.create(account=individual_client)

        assert encumbrance.account.client_id == individual_client.client_id

    def test_account_id(self):
        individual_client_ = IndividualClientFactory.create()
        reg_account = AccountFactory.create(client=individual_client_)
        encumbrance_ = IndividualEncumbranceFactory.create(account=individual_client_)

        assert reg_account.id == encumbrance_.getAccountID
