import dramatiq

from atrade_backend.market.models import Security


@dramatiq.actor(max_retries=0)
def save_security_definition(message):
    """
    Saves a security information from a Security Definition message to the database.

    :param message: A Security Definition FIX message (MsgType "d").
    """
    security = Security.from_message(message)
    security.save()
