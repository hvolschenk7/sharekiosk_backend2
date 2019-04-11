from django.db import models
from django.db.models import Q
from django.utils import timezone


class VATQueryset(models.QuerySet):
    def get_effective_rate(self):
        today = timezone.now().date()

        try:
            return self.values_list("rate", flat=True).get(
                (Q(start=None) | Q(start__lte=today))
                & (Q(end=None) | Q(end__gte=today))
            )
        except self.model.DoesNotExist:
            return None
