from django.conf import settings

from ....users.api.serializers import UserSerializer


class TestUserSerializer:
    def test_scramble_data(self, zanibal_user_data_sample):
        settings.ZANIBAL_DATA_SCRAMBLE = True
        serializer = UserSerializer(data=zanibal_user_data_sample)
        serializer.is_valid(raise_exception=True)

        attrs = serializer.validated_data
        attrs = serializer.validate(attrs)

        assert attrs["email"] != zanibal_user_data_sample["emailAddress1"]
