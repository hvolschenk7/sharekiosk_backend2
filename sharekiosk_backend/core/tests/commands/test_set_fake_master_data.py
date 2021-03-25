import operator
from datetime import date

import pytest
from allauth.account.models import EmailAddress
from django.contrib.auth import get_user_model

from sharekiosk_backend.clients.tests.factories import (
    IndividualFactory,
    IndividualClientFactory,
    CompanyClientFactory,
    TrustClientFactory,
    ResidentialAddressFactory,
    PostalAddressFactory,
    CompanyFactory,
    TrustFactory,
)
from sharekiosk_backend.core.management.commands.set_fake_master_data import Command
from sharekiosk_backend.users.tests.factories import UserFactory


def test_running_command_in_production_raises_exception(monkeypatch):
    cmd = Command()
    with monkeypatch.context() as m_ctx:
        m_ctx.setenv("DJANGO_SETTINGS_MODULE", "config.settings.production")
        with pytest.raises(
            RuntimeError, match="Cannot set fake master data in production environment!"
        ):
            cmd.handle()

    # Failsafe: also raise exception if environment variable is missing
    with monkeypatch.context() as m_ctx:
        m_ctx.delenv("DJANGO_SETTINGS_MODULE")
        with pytest.raises(
            RuntimeError, match="Cannot set fake master data in production environment!"
        ):
            cmd.handle()


@pytest.mark.django_db(transaction=True)
def test_fake_client_user_details_changes_client_users_but_not_staff_users():
    user_model = get_user_model()
    email_field = user_model.get_email_field_name()

    staff_users = UserFactory.create_batch(2, is_staff=True)
    client_users = UserFactory.create_batch(3, is_staff=False)

    cmd = Command()
    cmd._fake_client_user_details()

    # Staff users should be unchanged.
    # Non-staff users should have the fake field values
    for users, comparator in zip(
        (staff_users, client_users), (operator.ne, operator.eq)
    ):
        for user in users:
            user.refresh_from_db(fields=["last_name", email_field])
            assert comparator(user.last_name, Command.FAKE_LAST_NAME)
            assert comparator(getattr(user, email_field), Command.FAKE_EMAIL)

            for email_address in EmailAddress.objects.filter(
                user=user, email__iexact=getattr(user, email_field)
            ):
                assert comparator(email_address.email, Command.FAKE_EMAIL)


@pytest.mark.django_db(transaction=True)
def test_fake_dob_sets_fake_dob_for_all_individuals():
    fake_dob = date.fromisoformat(Command.FAKE_DOB)
    individuals = IndividualFactory.create_batch(3)

    cmd = Command()
    cmd._fake_dob()

    for individual in individuals:
        individual.refresh_from_db(fields=["date_of_birth"])
        assert individual.date_of_birth == fake_dob


@pytest.mark.django_db(transaction=True)
def test_fake_client_contact_details_changes_client_contacts_but_not_staff_contacts():
    staff_contacts = []
    non_staff_contacts = []

    for _ in range(2):
        for juristic_person_factory in [
            IndividualClientFactory,
            CompanyClientFactory,
            TrustClientFactory,
        ]:
            staff_client = juristic_person_factory.create(user__is_staff=True)
            staff_contacts.append(staff_client.juristic_person.contact)

            non_staff_client = juristic_person_factory.create(
                user__is_staff=False
            )  # Non-staff client
            non_staff_contacts.append(non_staff_client.juristic_person.contact)

    cmd = Command()
    cmd._fake_client_contact_details()

    # Staff users should be unchanged.
    # Non-staff users should have the fake field values
    for contacts, comparator in zip(
        (staff_contacts, non_staff_contacts), (operator.ne, operator.eq)
    ):
        for contact in contacts:
            contact.refresh_from_db(fields=["last_name", "cell_phone", "email_address"])
            assert comparator(contact.last_name, Command.FAKE_LAST_NAME)
            assert comparator(contact.cell_phone, Command.FAKE_CELL_PHONE)
            assert comparator(contact.email_address, Command.FAKE_EMAIL)


@pytest.mark.django_db(transaction=True)
def test_fake_addresses_fakes_all_addresses():
    residential_addresses = ResidentialAddressFactory.create_batch(2)
    postal_addresses = PostalAddressFactory.create_batch(2)

    cmd = Command()
    cmd._fake_addressess()

    for residential, postal in zip(residential_addresses, postal_addresses):
        residential.refresh_from_db(fields=["line_1", "line_2"])
        assert residential.line_1 == Command.FAKE_ADDR_LINE_1
        assert residential.line_2 == Command.FAKE_ADDR_LINE_2

        postal.refresh_from_db(fields=["line_1", "line_2"])
        assert postal.line_1 == Command.FAKE_ADDR_LINE_1
        assert postal.line_2 == Command.FAKE_ADDR_LINE_2


@pytest.mark.django_db(transaction=True)
def test_fake_company_details_fakes_all_company_details():
    companies = CompanyFactory.create_batch(2)

    cmd = Command()
    cmd._fake_company_details()

    for company in companies:
        company.refresh_from_db(fields=["name"])
        assert company.name == Command.FAKE_COMPANY_NAME


@pytest.mark.django_db(transaction=True)
def test_fake_trust_details_fakes_all_trust_details():
    trusts = TrustFactory.create_batch(2)

    cmd = Command()
    cmd._fake_trust_details()

    for trust in trusts:
        trust.refresh_from_db(fields=["name"])
        assert trust.name == Command.FAKE_COMPANY_NAME
