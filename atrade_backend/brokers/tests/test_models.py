from .factories import BrokerFactory


class TestBroker:
    def test_string_representation(self):
        test_broker = BrokerFactory.build(name="ACME")
        assert str(test_broker) == "ACME"
