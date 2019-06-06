import logging

from unsync import unsync
from wtfix.apps.base import MessageTypeHandlerApp, on
from wtfix.apps.store import BaseStore
from wtfix.protocol.common import MsgType

from atrade_backend.market import tasks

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
            # Send notifications on anything other than login / logout messages.
            message_key = BaseStore.get_key(
                self._session_app.session_id, self._session_app.target, message.seq_num
            )

            tasks.send_exchange_news_notification.send(message_key)

        return message

    # @unsync
    # @on(MsgType.Email)
    # async def on_email(self, message):
    #     logger.error(f"{self.name}: Unhandled email message ({message:t}).")
    #
    #     return message
