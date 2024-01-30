from rest_framework import serializers

from sharekiosk_backend.onboarding.models import Onboarding


class OnboardingSerializer(serializers.ModelSerializer):
    """
    Onboarding Serializer
    """
    class Meta:
        model = Onboarding
        fields = ["applicant_id", "status", "username", "email", "security_question",
                  "security_answer", "synced", "sync_error", "has_sync_error"]
        read_only_fields = ["created", "modified"]
