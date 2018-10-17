from rest_framework.generics import RetrieveAPIView
from rest_framework.renderers import JSONRenderer

from atrade_backend.clients.api.serializers import ClientSerializerV2, ClientSerializerV1
from atrade_backend.clients.models import Client
from atrade_backend.core.api.permissions import ModelPermissionsWithView


class RetrieveClientAPIViewV1(RetrieveAPIView):
    """
    Version 1 of the API for retrieving clients replicates the data structure produced by the legacy Zanibal system.
    """

    permission_classes = (ModelPermissionsWithView,)
    renderer_classes = (JSONRenderer,)

    model = Client
    serializer_class = ClientSerializerV1

    lookup_field = lookup_url_kwarg = "uuid"
    queryset = Client.objects.all()


client_view_v1 = RetrieveClientAPIViewV1.as_view()


class RetrieveClientAPIViewV2(RetrieveAPIView):
    """
    Version 2 of the API for retrieving clients reproduces the data structure directly from the database.
    """

    permission_classes = (ModelPermissionsWithView,)
    renderer_classes = (JSONRenderer,)

    model = Client
    serializer_class = ClientSerializerV2

    lookup_field = lookup_url_kwarg = "uuid"
    queryset = Client.objects.all()


client_view_v2 = RetrieveClientAPIViewV2.as_view()
