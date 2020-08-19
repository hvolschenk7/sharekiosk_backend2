import abc

from sharekiosk_backend.market.wtfix.protocol.argo.message_types import MsgType
from sharekiosk_backend.market.wtfix.protocol.argo.tags import Tag
from wtfix.protocol.spec import BaseProtocol


class ArgoFIXProtocol(BaseProtocol, abc.ABCMeta):
    """Argo's FIX implementation is based on FIX version 4.4 with some custom message tags defined as well."""

    name = "FIX"
    version = "4.4"
    _msg_types = MsgType
    _tags = Tag
