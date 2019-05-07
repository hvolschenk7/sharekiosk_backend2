import logging
from unsync import unsync
from wtfix.apps.base import MessageTypeHandlerApp, on
from wtfix.protocol.common import MsgType


logger = logging.getLogger(__name__)


class SentinelApp(MessageTypeHandlerApp):

    name = "sentinel"

    @unsync
    @on(MsgType.Reject)
    async def on_reject(self, message):
        logger.error(f"{self.name}: Unhandled rejection message ({message}).")

        return message

    @unsync
    @on(MsgType.BusinessMessageReject)
    async def on_business_message_reject(self, message):
        logger.error(f"{self.name}: Unhandled business message rejection ({message}).")

        return message

    @unsync
    @on(MsgType.News)
    async def on_news(self, message):
        logger.error(f"{self.name}: Unhandled news message ({message}).")

        return message

    # @unsync
    # @on(MsgType.Email)
    # async def on_email(self, message):
    #     logger.error(f"{self.name}: Unhandled email message ({message}).")
    #
    #     return message
