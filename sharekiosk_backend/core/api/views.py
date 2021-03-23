from django.utils.translation import ugettext_lazy as _
from rest_framework.generics import RetrieveAPIView, get_object_or_404
from rest_framework.permissions import IsAuthenticatedOrReadOnly
from rest_framework.renderers import JSONRenderer

from .serializers import ConnectionStatusSerializerV2
from ..models import ConnectionStatus


class ConnectionStatusAPIViewV2(RetrieveAPIView):

    host = None
    port = None

    permission_classes = (IsAuthenticatedOrReadOnly,)

    renderer_classes = (JSONRenderer,)
    serializer_class = ConnectionStatusSerializerV2

    def get_object(self):
        if self.host is None or self.port is None:
            raise ValueError(
                _(
                    "Must provide both a host name / IP and port number in order to check "
                    "connection status."
                )
            )

        return get_object_or_404(ConnectionStatus, host=self.host, port=self.port)
