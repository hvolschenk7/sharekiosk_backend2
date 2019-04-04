from django.db import models
from django.db.models import Q


class MarketOrderQueryset(models.QuerySet):
    def booked(self):
        from atrade_backend.clients.models import MarketOrder

        return self.filter(status=MarketOrder.STATUS_CHOICES.booked)

    def pending(self):
        from atrade_backend.clients.models import MarketOrder

        return self.filter(status=MarketOrder.STATUS_CHOICES.pending)

    def in_processing(self):
        from atrade_backend.clients.models import MarketOrder

        return self.filter(
            Q(status=MarketOrder.STATUS_CHOICES.pending)
            | Q(status=MarketOrder.STATUS_CHOICES.submitted)
        )
