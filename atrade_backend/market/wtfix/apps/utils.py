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
        logger.error(f"{self.name}: Unhandled rejection message ({message:t}).")

        return message

    @unsync
    @on(MsgType.BusinessMessageReject)
    async def on_business_message_reject(self, message):
        logger.error(
            f"{self.name}: Unhandled business message rejection ({message:t})."
        )

        return message

    @unsync
    @on(MsgType.News)
    async def on_news(self, message):
        if str(message.Headline) not in ["EXCHANGE_LOGON", "EXCHANGE_LOGOUT"]:
            # Report on anything other than login / logout messages.
            logger.error(f"{self.name}: Unhandled news message ({message:t}).")

        return message

    # @unsync
    # @on(MsgType.Email)
    # async def on_email(self, message):
    #     logger.error(f"{self.name}: Unhandled email message ({message:t}).")
    #
    #     return message
