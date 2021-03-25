import logging
import os
from datetime import date

from allauth.account.models import EmailAddress
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand

from sharekiosk_backend.clients.models import (
    Contact,
    ResidentialAddress,
    PostalAddress,
    Company,
    Individual,
    Trust,
)

logger = logging.getLogger(__name__)


class Command(BaseCommand):
    """
    Management command for faking out phone numbers and email addresses, as well as doing selective anonymization
    of a handful of database fields.
    """

    help = "Set fake master data for testing purposes."

    FAKE_COMPANY_NAME = "ACME Trading"
    FAKE_LAST_NAME = "Jones"
    FAKE_DOB = "1990-01-01"
    FAKE_CELL_PHONE = "+27115551234"
    FAKE_EMAIL = "nobody@abcd.com"
    FAKE_ADDR_LINE_1 = "South Street"
    FAKE_ADDR_LINE_2 = "111"

    def handle(self, *args, **options):

        if os.getenv("DJANGO_SETTINGS_MODULE", "config.settings.production") == (
            "config.settings.production"
        ):
            raise RuntimeError("Cannot set fake master data in production environment!")

        logger.info("Anonymizing all client-related master data...")

        self._fake_client_user_details()
        self._fake_dob()
        self._fake_client_contact_details()
        self._fake_addressess()
        self._fake_company_details()
        self._fake_trust_details()

        logger.info("Successfully anonymized all master data!")

    def _fake_client_user_details(self, batch_size=1_000):
        """Change last names and email addresses"""
        logger.info("Changing users and user email addresses...")

        user_model = get_user_model()
        email_field = user_model.get_email_field_name()

        client_users = user_model.objects.filter(is_staff=False)
        email_addresses = []

        for user in client_users:
            user.last_name = "Jones"
            client_user_email = getattr(user, email_field)

            for email_address in EmailAddress.objects.filter(
                user=user, email__iexact=client_user_email
            ):

                email_address.email = Command.FAKE_EMAIL
                email_addresses.append(email_address)

            setattr(user, email_field, Command.FAKE_EMAIL)

        user_model.objects.bulk_update(
            client_users, ["last_name", "email"], batch_size=batch_size
        )

        EmailAddress.objects.bulk_update(
            email_addresses, fields=["email"], batch_size=batch_size
        )

        logger.info(
            f"Changed {len(client_users)} user records and {len(email_addresses)} email addresses."
        )

    def _fake_dob(self, batch_size=1_000):
        logger.info("Changing dates of birth for individuals...")

        fake_dob = date.fromisoformat(Command.FAKE_DOB)

        individuals = Individual.objects.all()
        for individual in individuals:
            individual.date_of_birth = fake_dob

        Individual.objects.bulk_update(
            individuals, fields=["date_of_birth"], batch_size=batch_size
        )

        logger.info(f"Changed date of birth for {len(individuals)} individuals.")

    def _fake_client_contact_details(self, batch_size=1_000):
        logger.info("Changing client-related contact details...")

        contacts = Contact.objects.get_is_staff_user_contacts(is_staff=False)
        for contact in contacts:
            contact.last_name = Command.FAKE_LAST_NAME
            contact.cell_phone = Command.FAKE_CELL_PHONE
            contact.email_address = Command.FAKE_EMAIL

        Contact.objects.bulk_update(
            contacts,
            ["last_name", "cell_phone", "email_address"],
            batch_size=batch_size,
        )

        num_non_staff_contacts = len(contacts)
        num_staff_contacts = Contact.objects.count() - num_non_staff_contacts

        logger.info(
            f"Changed contact details for {num_non_staff_contacts} clients "
            f"(skipped {num_staff_contacts} staff-related contact details)."
        )

    def _fake_addressess(self, batch_size=1_000):
        logger.info("Changing address information...")

        num_addresses = 0
        for address_type in (ResidentialAddress, PostalAddress):
            addresses = address_type.objects.all()
            for address in addresses:
                address.line_1 = Command.FAKE_ADDR_LINE_1
                address.line_2 = Command.FAKE_ADDR_LINE_2

            address_type.objects.bulk_update(
                addresses, fields=["line_1", "line_2"], batch_size=batch_size
            )
            num_addresses += len(addresses)

        logger.info(f"Changed {num_addresses} residential and postal address records.")

    def _fake_company_details(self, batch_size=1_000):
        logger.info("Changing company details...")

        companies = Company.objects.all()
        for company in companies:
            company.name = Command.FAKE_COMPANY_NAME

        Company.objects.bulk_update(companies, fields=["name"], batch_size=batch_size)

        logger.info(f"Changed details for {len(companies)} companies.")

    def _fake_trust_details(self, batch_size=1_000):
        logger.info("Changing trust details...")

        trusts = Trust.objects.all()
        for trust in trusts:
            trust.name = Command.FAKE_COMPANY_NAME

        Trust.objects.bulk_update(trusts, fields=["name"], batch_size=batch_size)

        logger.info(f"Changed details for {len(trusts)} trusts.")
