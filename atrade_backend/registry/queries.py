from django.db import models


class HoldingsQueryset(models.QuerySet):
    def get_cash_holdings(self, account_id):
        """
        Convenience method for retrieving cash holdings. Will be useful of method for determining which holdings
        are 'cash' changes in the future. At the moment we check for the CASH_SYMBOL.

        :param account_id: The account_id of the Client to get the holdings for
        since the previous sync with the registry.
        :return: The 'Cash' component of the holdings for the given account_id as recorded by the registry.
        :raises: Holdings.DoesNotExist if no records can be found.
        """
        return self.get(account_id=account_id, symbol=self.model.CASH_SYMBOL)

    def get_security_holdings(self, account_id):
        """
        Convenience method for retrieving security holdings. Will be useful of method for determining which holdings
        are 'securities' changes in the future. At the moment we exclude the CASH_SYMBOL.

        :param account_id: The account_id of the Client to get the holdings for
        since the previous sync with the registry.
        :return: A Queryset of the security-related Holdings for the given input parameters
        """
        return self.filter(account_id=account_id, security_balance__gt=0).exclude(
            symbol=self.model.CASH_SYMBOL
        )
