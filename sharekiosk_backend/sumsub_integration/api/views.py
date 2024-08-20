import hashlib
import hmac
import logging

from django.conf import settings as django_settings
from django.shortcuts import get_object_or_404
from django.views.decorators.csrf import csrf_exempt
from django.utils.decorators import method_decorator
from django.utils.translation import ugettext_lazy as _

from rest_framework import status
from rest_framework.authentication import TokenAuthentication
from rest_framework.generics import GenericAPIView
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.renderers import JSONRenderer
from rest_framework.response import Response
from rest_framework.views import APIView

from sharekiosk_backend.core.views import JsonResultResponse

from sharekiosk_backend.sumsub_integration.models import SumsubApplicantInformation, SumsubApplicantResultInformation
from .serializers import (
    SumsubApplicantInformationCreateSerializer,
    SumsubApplicantInformationUpdateSerializer,
    SumsubApplicantResultInformationSerializer,
)
from sharekiosk_backend.sumsub_integration.tasks import update_applicant_information
from sharekiosk_backend.sumsub_integration.utils import (
    map_sumsub_applicant_information_to_fields,
    get_applicant_document_information
)

from ...clients.models import Client

logger = logging.getLogger('sumsub_integration')


@method_decorator(csrf_exempt, name='dispatch')
class SumsubIntegrationWebhookReceiverView(APIView):
    """A view to receive the Sumsub Integration Webhook Data"""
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

    @staticmethod
    def _process_received_sumsub_applicant_information(applicant_information):
        applicant_id = applicant_information['applicantId']
        if SumsubApplicantInformation.objects.filter(applicant_id=applicant_id).exists():
            mapped_sumsub_applicant_information = map_sumsub_applicant_information_to_fields(applicant_information)
            update_applicant_information.send(applicant_id, mapped_sumsub_applicant_information)
        else:
            logger.error(f"Received Sumsub Applicant Information: {applicant_id} that does not exist.")

    def post(self, request, *args, **kwargs):
        received_signature = request.headers.get("X-Payload-Digest")
        digest_algorithm = request.headers.get("X-Payload-Digest-Alg")

        if received_signature is None:
            return Response({
                "success": False,
                "message": "Permission denied."
            },
                status=status.HTTP_403_FORBIDDEN
            )

        if digest_algorithm != "HMAC_SHA256_HEX":
            return Response({
                "success": False,
                "message": "Operation not supported"
            },
                status=status.HTTP_400_BAD_REQUEST
            )
        is_valid = self.verify_signature(received_signature, request.body)
        if not is_valid:
            return Response({
                "success": False,
                "message": "Invalid signature. Permission denied."
            },
                status=status.HTTP_403_FORBIDDEN
            )
        logger.info(f"Received applicant information with details : {request.data}")
        self._process_received_sumsub_applicant_information(request.data)
        return Response({
            "success": True,
            "message": "Received client data"
        },
            status=status.HTTP_200_OK)


class CreateSumsubApplicantInformation(GenericAPIView):
    """
    A view to enable the creation of an applicant received from Sumsub.
    """

    authentication_classes = (TokenAuthentication,)

    permission_classes = (IsAuthenticated,)
    renderer_classes = (JSONRenderer,)

    serializer_class = SumsubApplicantInformationCreateSerializer

    def get(self, request, *args, **kwargs):
        uuid = request.query_params.get('uuid')
        client = get_object_or_404(Client, uuid=uuid)
        try:
            applicant = SumsubApplicantInformation.objects.get(client=client)
            serializer = self.get_serializer(applicant)
            return JsonResultResponse(
                True,
                _("Client exists with that uuid."),
                data=serializer.data
            )
        except SumsubApplicantInformation.DoesNotExist:
            return JsonResultResponse(
                False,
                _("Client does not exist."),
                status=status.HTTP_404_NOT_FOUND
            )

    def post(self, request):
        serializer = self.serializer_class(data=request.data)
        if serializer.is_valid():
            serializer.save()
            return JsonResultResponse(
                True,
                _("New client applicant ID added successfully!"),
                serializer.data,
            )
        return JsonResultResponse(
            False,
            _("Could not add new client applicant details"),
            serializer.errors
        )
