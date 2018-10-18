from rest_framework.generics import RetrieveAPIView, get_object_or_404
from rest_framework.renderers import JSONRenderer
from rest_framework.views import APIView

from .permissions import ClientViewPermission
from .serializers import ClientSerializerV2, ClientSerializerV1
from ..models import Client
from atrade_backend.core.api.permissions import ModelPermissionsWithView
from atrade_backend.core.views import JsonResponseResultMixin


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


class RetrieveClientNameAPIViewV1(JsonResponseResultMixin, APIView):
    """
    API for retrieving basic client information: UUID, name, and account ID.
    """

    permission_classes = (ClientViewPermission,)
    renderer_classes = (JSONRenderer,)

    def get(self, request, account_id, *args, **kwargs):
        client = get_object_or_404(Client, account_id=account_id)
        return self.get_result(
            True,
            f"Successfully retrieved client with account_id '{account_id}'.",
            {
                "uuid": client.uuid,
                "account_id": client.account_id,
                "name": str(client),
            }
        )


client_name_view_v1 = RetrieveClientNameAPIViewV1.as_view()
