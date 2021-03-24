import json
import random

from factory import Faker
from factory.django import DjangoModelFactory

from ..models import ConnectionStatus


class ConnectionStatusFactory(DjangoModelFactory):
    host = Faker("ipv4")
    port = Faker("pyint")

    class Meta:
        model = ConnectionStatus
        django_get_or_create = ("host", "port")


class FixtureFactoryMeta(type):
    """
    Simple meta class so that we can access 'fixtures' as a class property.

    See: https://stackoverflow.com/questions/128573/using-property-on-classmethods
    """

    _fixtures = None

    def __init__(cls, *args, **kwargs):
        super().__init__(*args, **kwargs)
        cls._fixtures = None

    @classmethod
    def _convert_related_field_names(mcs, model, fixtures):
        """
        Fixture files can contain references to related objects.

        The Django ORM convention is to reference such fields by their ID (i.e. primary key) using a field name
        that ends in '_id'.

        This function scans through a given set of fixtures and converts field names as necessary to that the
        fixture can be used to construct model instances in Django.

        :param model: The Django ORM model that the fixtures are for.
        :param fixtures: A list of fixtures, loaded from a fixture file.
        :return: The list of fixtures, with '_id' appended to all field names that reference foreign objects.
        """
        mappings = {
            f.name: f.column for f in model._meta.concrete_fields if f.is_relation
        }

        if len(mappings) == 0:
            # No related fields in Model, nothing to do.
            return fixtures

        fields_to_convert = mappings.keys()

        for fixture in fixtures:
            fields = fixture["fields"]

            for field_name in fields_to_convert:
                try:
                    fields[mappings[field_name]] = fields[field_name]
                    del fields[field_name]
                except KeyError:
                    # Field does not exist in fixture - ignore
                    pass

        return fixtures

    @property
    def fixtures(cls):
        # Only read fixtures from file once
        if cls._fixtures is None:
            with open(cls.file_path) as f:
                cls._fixtures = json.load(f)

        return cls._convert_related_field_names(cls.model, cls._fixtures)


class FixtureFactory(metaclass=FixtureFactoryMeta):
    """
    A 'factory' for initializing test models from a fixture file.

    Useful for situations where you need to use predictable, pre-prepared, test data sets.
    """

    model = None
    unique_fields = (
        tuple()
    )  # The fields that can be used to select unique instances of the fixture from the DB.
    file_path = None

    fixture_pool = []

    @classmethod
    def random_choice(cls):
        """
        Pick a random fixture from the list of available fixtures.

        Fixtures will start to repeat once all available fixtures have been consumed.

        :return: A random fixture from the json file.
        """
        try:
            return cls.fixture_pool.pop(random.choice(range(len(cls.fixture_pool))))
        except IndexError:
            # All fixtures consumed, re-initialize pool from full list of available fixtures.
            cls.fixture_pool = cls.fixtures.copy()
            return cls.random_choice()

    @classmethod
    def get_select_key(cls, fields, unique=None):
        """
        Uses the fields listed in 'unique' to build a key that can be used to look up a fixture in the database.

        :param fields: The fixture's fields, including field values.
        :param unique: The list of fields that should be used to construct the key.
        :return:
        """
        if unique is None:
            unique = cls.unique_fields

        kwargs = {}
        for field in unique:
            kwargs[field] = fields[field]

        return kwargs

    @classmethod
    def build(cls, index=None):
        """
        Initialize and return a new model object.

        :param index: The index of the fixture in the json file that should be used to construct the model. A fixture
        will be selected randomly if this parameter is omitted.
        :return: A new model instance
        """
        if index is None:
            choice = cls.random_choice()
        else:
            choice = cls.fixtures[index]

        fields = {"pk": choice["pk"], **choice["fields"]}

        return cls.model(**fields)

    @classmethod
    def create(cls, index=None, unique=None):
        """
        Create and save a model object to the database, or return an existing instance using the selection key
        defined by 'unique.

        :param index: The index of the fixture in the json file that should be used to construct the model. A fixture
        will be selected randomly if this parameter is omitted.
        :param unique: A list of fields that make up the key that can be used to select unique instances from the
        database (using the primary key should usually be sufficient).
        :return: A new model instance
        """
        if index is None:
            choice = cls.random_choice()
        else:
            choice = cls.fixtures[index]

        fields = {"pk": choice["pk"], **choice["fields"]}

        kwargs = cls.get_select_key(fields, unique=unique)

        return cls.model.objects.get_or_create(defaults=fields, **kwargs)[0]

    @classmethod
    def delete_all(cls):
        """
        Delete all instances of this type.
        """
        cls.model.objects.all().delete()

    @classmethod
    def create_all(cls):
        """
        Create model instances using all fixtures that are available in the json file.
        """
        for fixture in cls.fixtures:
            fields = {"pk": fixture["pk"], **fixture["fields"]}

            cls.model(**fields).save()
