from django.conf import settings
from rest_framework import serializers

from ..models import User


class UserSerializerV1(serializers.ModelSerializer):

    active = serializers.BooleanField(source="is_active")

    emailAddress1 = serializers.CharField(source="email")
    portalUserName = serializers.CharField(
        allow_blank=False, required=True, source="username"
    )
    portalPassword = serializers.CharField(source="password", required=False)

    secretQuestion = serializers.CharField(source="security_question", required=False)
    secretAnswer = serializers.CharField(source="security_answer", required=False)

    forcePasswordReset = serializers.BooleanField(
        source="force_password_reset", required=False
    )

    class Meta:
        model = User

        fields = (
            "active",
            "emailAddress1",
            "portalUserName",
            "portalPassword",
            "secretQuestion",
            "secretAnswer",
            "forcePasswordReset",
        )

    def validate(self, attrs):

        if settings.ZANIBAL_DATA_SCRAMBLE is True:
            attrs["email"] = "portal@atrade.co.za"
            attrs["password"] = "!Password123#"

        return attrs


class UserSerializerV2(serializers.ModelSerializer):

    class Meta:
        model = User

        fields = (
            "uuid",
            "username",
            "first_name",
            "last_name",
            "email",
            "security_question",
            "security_answer",
            "force_password_reset",
            "is_staff",
            "is_active",
            "last_login",
        )
