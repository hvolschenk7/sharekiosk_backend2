import faker
import pytest
from allauth.account.adapter import get_adapter
from django.core.mail import EmailMessage
from django.db import connection

from sharekiosk_backend.clients.tests.factories import MarketOrderFactory


@pytest.fixture
def email_msg(db) -> EmailMessage:
    """
    Prepare a test email message.

    See `sharekiosk_backend.users.adapters.send_mail()` for details.
    """
    order = MarketOrderFactory.build()

    context = {"broker": connection.tenant, "order": order}
    template_prefix = "clients/email/market_order_receipt"
    email = faker.Faker().email()

    email_definition = get_adapter().render_mail(template_prefix, email, context)
    msg = EmailMessage(
        email_definition["subject"],
        email_definition["bodies"]["html"],
        email_definition["from_email"],
        [email_definition["email"]],
    )
    msg.content_subtype = "html"  # Main content is now text/html
    return msg
