from rest_framework import serializers


class UserMixin(serializers.Serializer):

    active = serializers.BooleanField(source="is_active")
    accountOpened = serializers.IntegerField(source="date_joined")

    emailAddress1 = serializers.CharField(source="email")
    portalUserName = serializers.CharField(source="username")

    secretQuestion = serializers.CharField(source="security_question")
    secretAnswer = serializers.CharField(source="security_answer")

    forcePasswordReset = serializers.BooleanField(source="force_password_reset")

    class Meta:
        fields = (
            "is_active",
            "date_joined",
            "email",
            "username",
            "security_question",
            "security_answer",
            "force_password_reset"
        )

