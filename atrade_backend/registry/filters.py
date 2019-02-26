from atrade_backend.clients.filters import ClientFilter
from atrade_backend.registry.models import Transaction


class TransactionFilter(ClientFilter):

    class Meta:
        model = Transaction
        fields = ["date"]
