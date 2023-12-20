from rest_framework.renderers import (
    JSONRenderer
)
from rest_framework.permissions import AllowAny

from rest_framework.viewsets import ModelViewSet

from sharekiosk_backend.onboarding.models import Onboarding
from .serializers import OnboardingSerializer


class OnboardingViewSet(ModelViewSet):
    """ Onboarding ViewSet"""
    permission_classes = [AllowAny,]
    serializer_class = OnboardingSerializer
    renderer_classes = (JSONRenderer,)
    queryset = Onboarding.objects.all()
    lookup_field = "id"
