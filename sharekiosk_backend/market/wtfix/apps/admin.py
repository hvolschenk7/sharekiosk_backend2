import asyncio

from wtfix.apps.admin import AuthenticationApp
from wtfix.apps.sessions import ClientSessionApp
from wtfix.conf import settings
from wtfix.message import admin

logger = settings.logger


class ArgoAuthenticationApp(AuthenticationApp):
    """An authentication app that injects some proprietary tags required by Argo"""

    async def logon(self):
        """
        Log on to the FIX server using the provided credentials.
        """
        logger.info(f"{self.name}: Logging in...")

        logon_msg = admin.LogonMessage(
            self.username, self.password, heartbeat_int=self.heartbeat_int
        )

        # Add custom Argo tag(s)
        logon_msg.ClientAppVersion = "344"

        self.reset_seq_nums = not self.pipeline.apps[ClientSessionApp.name].is_resumed
        if self.reset_seq_nums:
            logon_msg.ResetSeqNumFlag = True

        if self.test_mode is True:
            logon_msg.TestMessageIndicator = True

        logger.info(f"{self.name}: Logging in with: {logon_msg:t}...")
        # Don't need to block while we send logon message
        asyncio.create_task(self.send(logon_msg))

        await self.logged_in_event.wait()

        logger.info(f"Successfully logged on!")
