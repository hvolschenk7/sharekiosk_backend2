from django.db import models
from django.db.models import CASCADE
from factory import SubFactory
from factory.django import DjangoModelFactory


class DummyModel(models.Model):
    field_a = models.CharField(max_length=20)
    field_2 = models.CharField(max_length=20)
    field_c = models.CharField(max_length=20)

    class Meta:
        managed = False


class DummyNestingModel(models.Model):
    field_1 = models.CharField(max_length=20)
    field_2 = models.CharField(max_length=20)
    field_3 = models.CharField(max_length=20)

    nested = models.ForeignKey(
        DummyModel, on_delete=CASCADE, related_name="nesting_model"
    )

    class Meta:
        managed = False


class DummyRelatedModel(models.Model):
    parent = models.ForeignKey(
        DummyNestingModel, on_delete=CASCADE, related_name="related_models"
    )
    field_4 = models.CharField(max_length=20)

    class Meta:
        managed = False


class DummyModelFactory(DjangoModelFactory):
    field_a = "nested_value_a"
    field_2 = "nested_value_2"
    field_c = "nested_value_c"

    class Meta:
        model = DummyModel


class DummyRelatedModelFactory(DjangoModelFactory):
    class Meta:
        model = DummyRelatedModel


class DummyNestingModelFactory(DjangoModelFactory):
    field_1 = "nesting_value_1"
    field_2 = "nesting_value_2"
    field_3 = "nesting_value_3"

    nested = SubFactory(DummyModelFactory)

    class Meta:
        model = DummyNestingModel
