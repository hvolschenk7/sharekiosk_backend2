from rest_framework.generics import ListAPIView
from rest_framework.permissions import DjangoModelPermissionsOrAnonReadOnly
from rest_framework.renderers import JSONRenderer

from atrade_backend.market.api.serializers import SecuritySerializerV1
from ..models import Security


class SecurityListAPIViewV1(ListAPIView):
    """
    Version 1 of the API for retrieving a list of securities reproduces the data structure directly from the database.
    """

    # TODO: switch to only allowing access for authenticated users via token
    permission_classes = (DjangoModelPermissionsOrAnonReadOnly,)
    renderer_classes = (JSONRenderer,)

    model = Security
    serializer_class = SecuritySerializerV1

    queryset = Security.objects.all()


security_list_view_v1 = SecurityListAPIViewV1.as_view()
