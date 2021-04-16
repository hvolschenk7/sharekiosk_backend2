import logging
import re

from django.core.management.base import BaseCommand

from sharekiosk_backend.comments.models import WorkflowComment

logger = logging.getLogger(__name__)


# TODO: Remove this command after deployment of v2 of ShareKiosk backend
class Command(BaseCommand):
    """
    Management command for fetching estate late clients that accidentally had their date of deaths set to 'None'.
    Explained further in https://github.com/a-trade-brokerage/sharekiosk-portal/issues/324.

    Note: This function doesn't check the permissions of the user that did the edit. This is because at the time of
    implementation, all the records returned were changed by non-admin users.
    """

    help = "Fetch estate late clients that accidentally had their date of deaths unset"

    def handle(self, *args, **options):
        pattern = r"'Date_of_death' from '([\d-]+)' to 'None'"

        comments = WorkflowComment.objects.filter(
            content_type_id=39, comment__iregex=pattern
        )

        logger.info(f"Found {comments.count()} affected records")
        for comment in comments:
            date_of_death = re.search(pattern, comment.comment).group(1)
            logger.info(
                f"Date of death for {comment.user_name} was {date_of_death}, changed on {comment.created}"
            )
