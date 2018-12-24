from unsync import unsync
from wtfix.apps.parsers import BasicMessageParserApp
from wtfix.protocol.common import Tag


class FourAXMessageParserApp(BasicMessageParserApp):
    @unsync
    async def initialize(self, *args, **kwargs):
        await super().initialize(*args, **kwargs)

        self.add_group_templates(
            {
                Tag.DerivativeSymbolSfx: [
                    Tag.DerivativeSecurityIDSource,
                    Tag.DerivativeSecurityID,
                ],  # SecurityDefinition
                Tag.NoSecurityAltID: [
                    Tag.SecurityAltID,
                    Tag.SecurityAltIDSource,
                ],  # Security display name
                Tag.NoEvents: [
                    Tag.EventType,
                    Tag.EventDate,
                    Tag.EventTime,
                    Tag.UnitOfMeasureQty,
                ],  # Events
            }
        )
