from atrade_backend.market.models import Security
from atrade_backend.market.tasks import save_security_definition


def test_save_security_definition(security_definition_message):
    try:
        Security.objects.get(id=security_definition_message.SecurityID)
    except Security.DoesNotExist:

        save_security_definition(security_definition_message)
        security = Security.objects.get(id=security_definition_message.SecurityID)

        assert security.id == security_definition_message.SecurityID

        return

    assert False  # Should not reach here.
