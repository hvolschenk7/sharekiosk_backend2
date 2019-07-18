from django.contrib.auth.models import Group

import factory.fuzzy

from faker import Faker
from faker_e164.providers import E164Provider


factory.Faker.add_provider(E164Provider)
fake = Faker()


class GroupFactory(factory.DjangoModelFactory):
    name = factory.Faker("pystr", max_chars=20)

    class Meta:
        model = Group
