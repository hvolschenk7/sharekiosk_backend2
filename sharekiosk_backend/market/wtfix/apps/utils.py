import logging

from unsync import unsync
from wtfix.apps.base import MessageTypeHandlerApp, on
from wtfix.apps.sessions import ClientSessionApp
from wtfix.apps.store import BaseStore
from wtfix.protocol.common import MsgType

from sharekiosk_backend.market import tasks

logger = logging.getLogger(__name__)


class SentinelApp(MessageTypeHandlerApp):

    name = "sentinel"

    def __init__(self, name, *args, **kwargs):
        super().__init__(name, *args, **kwargs)

        self._session_app = None

    @unsync
    async def initialize(self, *args, **kwargs):
        self._session_app = self.pipeline.apps[
            ClientSessionApp.name
        ]  # Micro-optimization: store local reference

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

            tasks.distribute_exchange_news_notification_emails.send(message_key)

        return message

    # @unsync
    # @on(MsgType.Email)
    # async def on_email(self, message):
    #     logger.error(f"{self.name}: Unhandled email message ({message:t}).")
    #
    #     return message
