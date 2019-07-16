from decimal import Decimal

import pytest

from sharekiosk_backend.clients.tests.factories import CompanyClientFactory
from sharekiosk_backend.market.tests.factories import SecurityFactory
from sharekiosk_backend.registry.models import Holdings
from sharekiosk_backend.registry.tests.factories import HoldingsFactory


class TestHoldingsQueryset:
    def test_get_cash_holdings_client_no_linked_raises_exception(self):
        with pytest.raises(Holdings.DoesNotExist):
            Holdings.objects.get_cash_holdings(None)

    def test_get_cash_holdings_returns_cash_holdings(self):
        proto_client_company = CompanyClientFactory.create()
        holdings = HoldingsFactory.create(
            account_id=proto_client_company.account_id, symbol=Holdings.CASH_SYMBOL
        )
        assert (
            Holdings.objects.get_cash_holdings(proto_client_company.account_id)
            == holdings
        )

    def test_get_security_holdings_returns_security_holdings(
        self, proto_client_individual_with_holdings
    ):
        security = SecurityFactory.create()

        HoldingsFactory.create(  # Registry holdings
            account_id=proto_client_individual_with_holdings.account_id,
            client_id=proto_client_individual_with_holdings.client_id,
            available_security=Decimal(25.00),
            locked_security=Decimal(0.00),
            security_balance=Decimal(25.00),
            symbol=security.symbol,
        )

        holdings = proto_client_individual_with_holdings.holdings
        assert len(holdings) == 2
