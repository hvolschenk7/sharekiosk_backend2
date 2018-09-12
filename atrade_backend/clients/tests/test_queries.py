import pytest

from ...clients.models import Client
from ...clients.tests.factories import IndividualClientFactory, CompanyClientFactory, TrustClientFactory


class TestClientQueryset:
    @pytest.mark.django_db
    def test_fica_compliant(self):

        fica_approved = IndividualClientFactory.create()
        fica_approved.juristic_person.fica_compliant = True
        fica_approved.juristic_person.save()

        CompanyClientFactory.create()
        TrustClientFactory.create()
        assert Client.objects.fica_compliant().count() == 1

    @pytest.mark.django_db
    def test_not_fica_compliant(self):

        IndividualClientFactory.create_batch(3)
        CompanyClientFactory.create()
        TrustClientFactory.create()
        assert Client.objects.not_fica_compliant().count() == 5
