from ...factories import IndividualEncumbranceFactory
from sharekiosk_backend.encumbrances.api.serializers.serializers import EncumbranceSerializer


class TestEncumbranceSerializer:
    def test_contains_expected_fields(self):
        encumbrance = IndividualEncumbranceFactory.build()
        self.serializer = EncumbranceSerializer(instance=encumbrance)
        expected_data_dict = {
            "id": 354,
            "account": "1109684",
            "security_id": "1000000146",
            "registry_id": "530",
            "symbol": "4ANWKH",
            "quantity": "128813.000000",
            "date_from": "2020-07-09T02:00:00+02:00",
            "date_to": "2020-07-09T02:00:00+02:00",
            "sessionary_details": "NWK Holdings",
            "sessionary_phone": "0111008352",
            "status": 1,
            "last_update_time": "2022-06-24T12:43:21.330158+02:00",
            "created_ts": "2020-09-09T15:39:55.337000+02:00",
            "updated_ts": "2021-02-16T15:44:06+02:00"
        }
        assert expected_data_dict.keys() == self.serializer.data.keys()
