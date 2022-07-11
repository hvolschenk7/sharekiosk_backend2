from rest_framework.viewsets import ModelViewSet
from rest_framework.renderers import JSONRenderer
from rest_framework.authentication import TokenAuthentication
from rest_framework.permissions import IsAuthenticated

from ..prelist import serializers
from ..prelist import models


class PreListModelViewSet(ModelViewSet):
    authentication_classes = (TokenAuthentication,)
    permission_classes = (IsAuthenticated,)
    serializer_class = serializers.PrelistModelSerializer
    renderer_classes = (JSONRenderer,)
    queryset = models.PreList.objects.all()


class PreListCommitmentModelViewSet(ModelViewSet):
    authentication_classes = (TokenAuthentication,)
    permission_classes = (IsAuthenticated,)
    serializer_class = serializers.PreListCommitmentModelSerializer
    renderer_classes = (JSONRenderer,)
    queryset = models.PreListCommitment.objects.all()
