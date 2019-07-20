import pytest
from wtfix.message.message import generic_message_factory


@pytest.fixture
def fix_message_ab():
    return generic_message_factory((1, "a"), (2, "bb"))
