import pytest

from sharekiosk_backend.registry.api.serializers.four_a_x import (
    AccountSerializer4AX,
    PositionSerializer4AX,
)
from sharekiosk_backend.registry.tests.factories import AccountFactory, PositionFactory


class TestAccountSerializer4AX:
    def test_to_internal_value_pre_quantizes_decimals(self):
        account = AccountFactory.build()
        serializer = AccountSerializer4AX(account)

        data = serializer.data
        # Add some extra decimals that will exceed our internal DB representation
        data["available_cash"] = "1234567890.1234567890"

        ret = serializer._to_internal_value_pre(data=data)

        check_serializer = AccountSerializer4AX(data=ret)

        # Check that the quantized decimals meet the Django model requirements
        assert check_serializer.is_valid(raise_exception=True)
        assert check_serializer.data["available_cash"] == "1234567890.123456"


class TestPositionSerializer4AX:
    def test_to_internal_value_pre_quantizes_decimals(self):
        position = PositionFactory.build()
        serializer = PositionSerializer4AX(position)

        data = serializer.data
        # Add some extra decimals that will exceed our internal DB representation
        data["available_qty"] = "1234567890.1234567890"

        ret = serializer._to_internal_value_pre(data=data)

        check_serializer = PositionSerializer4AX(data=ret)

        # Check that the quantized decimals meet the Django model requirements
        assert check_serializer.is_valid(raise_exception=True)
        assert check_serializer.data["available_qty"] == "1234567890.123456"


@pytest.mark.skip("Waiting for new implementation pull request to be merged")
class TestTransactionSerializer4AX:
    pass
