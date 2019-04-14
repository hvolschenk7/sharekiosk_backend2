from django.db import models


class SecurityQueryset(models.QuerySet):
    def get_symbols_for_ids(self, security_ids=None):

        if security_ids is None or len(security_ids) == 0:
            return self.values_list("id", "symbol").all()
        else:
            return self.values_list("id", "symbol").filter(id__in=security_ids)

    def get_ids_for_symbols(self, symbols=None):

        if symbols is None or len(symbols) == 0:
            return self.values_list("id", "symbol").all()
        else:
            return self.values_list("id", "symbol").filter(symbol__in=symbols)
