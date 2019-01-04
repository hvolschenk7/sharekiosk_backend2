from rest_framework import serializers

from atrade_backend.market import models


class SecuritySerializerV1(serializers.ModelSerializer):
    class Meta:
        model = models.Security
        fields = (
            "id",
            "name",
            "security_desc",
            "symbol",
        )
