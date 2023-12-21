from rest_framework.renderers import (
    JSONRenderer
)
from rest_framework.permissions import AllowAny

from rest_framework.viewsets import ModelViewSet

from sharekiosk_backend.onboarding.models import Onboarding
from .serializers import OnboardingSerializer

from sharekiosk_backend.onboarding.constants import client
from sharekiosk_backend.onboarding.utils import create_client
from rest_framework.response import Response
from rest_framework.views import APIView


class OnboardingViewSet(ModelViewSet):
    """ Onboarding ViewSet"""
    permission_classes = [AllowAny,]
    serializer_class = OnboardingSerializer
    renderer_classes = (JSONRenderer,)
    queryset = Onboarding.objects.all()
    lookup_field = "id"


class OnboardingCreateView(APIView):
    """Onboarding Create View."""
    permission_classes = [AllowAny, ]
    # authentication_classes = [AllowAny,]


    def get(self, request):
        applicant = 'dd2c3524-bf2a-419a-8048-3123da9a0f05'
        response = create_client(client, applicant)
        return Response(response)




