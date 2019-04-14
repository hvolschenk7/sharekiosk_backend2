from django.db import models

from atrade_backend.market.models import Security


class HoldingsQueryset(models.QuerySet):
    def get_holdings_for_security_ids(self, account_id, security_ids=None):

        symbols = [
            mapping[1]
            for mapping in Security.objects.get_symbols_for_ids(
                security_ids=security_ids
            )
        ]
        return self.filter(account_id=account_id, sybmol__in=symbols)
