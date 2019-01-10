from rest_framework.authentication import TokenAuthentication
from rest_framework.generics import RetrieveAPIView, get_object_or_404
from rest_framework.permissions import IsAuthenticated
from rest_framework.renderers import JSONRenderer
from rest_framework.views import APIView
from django.utils.translation import ugettext_lazy as _

from .permissions import ClientViewPermission
from .serializers import ClientSerializerV2, ClientSerializerV1
from ..models import Client
from atrade_backend.core.api.permissions import ModelPermissionsWithView
from atrade_backend.core.views import JsonResponseResultMixin


class RetrieveClientAPIViewV1(RetrieveAPIView):
    """
    Version 1 of the API for retrieving clients replicates the data structure produced by the legacy Zanibal system.
    """

    authentication_classes = (TokenAuthentication,)

    permission_classes = (ModelPermissionsWithView,)
    renderer_classes = (JSONRenderer,)

    model = Client
    serializer_class = ClientSerializerV1

    lookup_field = lookup_url_kwarg = "uuid"
    queryset = Client.objects.all()


client_view_v1 = RetrieveClientAPIViewV1.as_view()


class RetrieveUserClientAPIViewV1(JsonResponseResultMixin, RetrieveClientAPIViewV1):
    """
    Retrieves the client for an associated user based on the user's AuthenticationToken.
    """

    authentication_classes = (TokenAuthentication,)

    # Implementation ensures that only the authenticated user's own client instance can be retrieved.
    permission_classes = (IsAuthenticated,)

    lookup_field = "user__id"
    lookup_url_kwarg = None

    token = None

    def get_object(self):
        queryset = self.filter_queryset(self.get_queryset())

        filter_kwargs = {self.lookup_field: self.request.user.id}
        try:
            obj = queryset.get(**filter_kwargs)
        except self.model.DoesNotExist:
            return None

        # May raise a permission denied
        self.check_object_permissions(self.request, obj)

        return obj

    def retrieve(self, request, *args, **kwargs):
        instance = self.get_object()
        if instance is None:
            return self.get_result(
                False,
                _("No client record found for user"),
                [{"code": "no_linked_client", "detail": self.request.user.username}],
            )

        serializer = self.get_serializer(instance)

        return self.get_result(True, _("Found client"), serializer.data)


user_client_view_v1 = RetrieveUserClientAPIViewV1.as_view()


class RetrieveClientAPIViewV2(RetrieveAPIView):
    """
    Version 2 of the API for retrieving clients reproduces the data structure directly from the database.
    """

    authentication_classes = (TokenAuthentication,)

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

    authentication_classes = (TokenAuthentication,)

    permission_classes = (ClientViewPermission,)
    renderer_classes = (JSONRenderer,)

    def get(self, request, account_id, *args, **kwargs):
        client = get_object_or_404(Client, account_id=account_id)
        return self.get_result(
            True,
            f"Successfully retrieved client with account_id '{account_id}'.",
            {"uuid": client.uuid, "account_id": client.account_id, "name": str(client)},
        )


client_name_view_v1 = RetrieveClientNameAPIViewV1.as_view()
