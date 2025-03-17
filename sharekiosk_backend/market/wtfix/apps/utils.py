from asgiref.sync import sync_to_async
from wtfix.apps.base import MessageTypeHandlerApp, on
from wtfix.apps.sessions import ClientSessionApp
from wtfix.apps.store import BaseStore
from wtfix.conf import settings
from wtfix.protocol.contextlib import connection

from sharekiosk_backend.market import tasks

logger = settings.logger


class SentinelApp(MessageTypeHandlerApp):

    name = "sentinel"

    def __init__(self, name, *args, **kwargs):
        super().__init__(name, *args, **kwargs)

        self._session_app = None

    async def initialize(self, *args, **kwargs):
        self._session_app = self.pipeline.apps[
            ClientSessionApp.name
        ]  # Micro-optimization: store local reference

    @on(connection.protocol.MsgType.Reject)
    async def on_reject(self, message):
        logger.error(f"{self.name}: Unhandled rejection message ({message:t}).")

        return message

    @on(connection.protocol.MsgType.BusinessMessageReject)
    async def on_business_message_reject(self, message):
        logger.error(
            f"{self.name}: Unhandled business message rejection ({message:t})."
        )

        return message

    @on(connection.protocol.MsgType.News)
    async def on_news(self, message):
        if str(message.Headline) not in ["EXCHANGE_LOGON", "EXCHANGE_LOGOUT"]:
            # Send notifications on anything other than login / logout messages.
            message_key = BaseStore.get_key(
                self._session_app.session_id, self._session_app.target, message.seq_num
            )

            # await sync_to_async(tasks.distribute_exchange_news_notification_emails.send)(
            #     message_key, connection.name
            # )

        return message

    # @on(connection.protocol.MsgType.Email)
    # async def on_email(self, message):
    #     logger.error(f"{self.name}: Unhandled email message ({message:t}).")
    #
    #     return message
