import datetime
import factory
import pytz

from django.utils import timezone

from factory import Faker
from factory.django import DjangoModelFactory

from ..models import Encumbrance


class IndividualEncumbranceFactory(DjangoModelFactory):
    account = factory.SubFactory(
        "sharekiosk_backend.clients.tests.factories.IndividualClientFactory"
    )
    security_id = Faker("pystr", min_chars=10, max_chars=10)
    registry_id = Faker("pyint")
    quantity = Faker("pyint")
    date_from = datetime.datetime(2015, 8, 15, 8, 15, 12, 0, pytz.UTC)
    date_to = datetime.datetime(2015, 8, 15, 8, 15, 12, 0, pytz.UTC)
    sessionary_details = Faker("pystr", min_chars=10, max_chars=10)
    sessionary_phone = Faker("pystr", min_chars=13, max_chars=13)
    symbol = Faker("pystr", min_chars=1)
    status = Faker("pyint", min_value=0, max_value=1, step=1)
    last_update_time = timezone.now()
    created_ts = timezone.now()
    updated_ts = timezone.now()

    class Meta:
        model = Encumbrance
