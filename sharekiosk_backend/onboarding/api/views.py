import hashlib
import hmac
import logging

from django.conf import settings as django_settings
from django.views.decorators.csrf import csrf_exempt
from django.utils.decorators import method_decorator

from rest_framework import status
from rest_framework.renderers import (
    JSONRenderer
)
from rest_framework.permissions import AllowAny

from rest_framework.viewsets import ModelViewSet

from sharekiosk_backend.onboarding.models import Onboarding
from .serializers import OnboardingSerializer

from rest_framework.response import Response
from rest_framework.views import APIView

logger = logging.getLogger('onboarding_tasks')


class OnboardingViewSet(ModelViewSet):
    """ Onboarding ViewSet"""
    permission_classes = [AllowAny,]
    serializer_class = OnboardingSerializer
    renderer_classes = (JSONRenderer,)
    queryset = Onboarding.objects.all()
    lookup_field = "id"


@method_decorator(csrf_exempt, name='dispatch')
class SumsubWebhookReceiverView(APIView):
    """A view to receive the Sumsub Webhook Data"""
    permission_classes = [AllowAny]

    @staticmethod
    def verify_signature(received_signature: str, payload):
        sumsub_webhook_key = django_settings.SUMSUB_WEBHOOK_KEY or None
        if sumsub_webhook_key:
            computed_digest = hmac.new(
                bytes(sumsub_webhook_key, 'utf-8'),
                bytes(payload),
                hashlib.sha256
            ).hexdigest()

            if computed_digest == received_signature:
                return True
            return False
        else:
            raise Exception("Sumsub Webhook Key not present")

    def post(self, request, *args, **kwargs):
        received_signature = request.headers.get("X-Payload-Digest")
        digest_algorithm = request.headers.get("X-Payload-Digest-Alg")

        if received_signature is None:
            return Response({
                "success": False,
                "message": "Permission denied.",
                "data": []
            },
            status=status.HTTP_403_FORBIDDEN
        )

        if digest_algorithm != "HMAC_SHA256_HEX":
            return Response({
                "success": False,
                "message": "Operation not supported",
                "data": []
            },
            status=status.HTTP_400_BAD_REQUEST
        )

        is_valid = self.verify_signature(received_signature, request.body)
        if not is_valid:
            return Response({
                "success": False,
                "message": "Invalid signature. Permission denied.",
                "data": []
            },
            status=status.HTTP_403_FORBIDDEN
        )
        return Response({
            "success": True,
            "message": "Received client data",
            "data": []
        },
        status=status.HTTP_200_OK)
