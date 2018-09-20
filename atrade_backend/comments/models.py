from django.conf import settings
from django.contrib.contenttypes.models import ContentType
from django.utils.encoding import force_text
from model_utils import FieldTracker
from model_utils.models import TimeStampedModel
from django_comments.abstracts import BaseCommentAbstractModel, COMMENT_MAX_LENGTH
from django.db import models
from django.utils.translation import ugettext_lazy as _
from ..comments.queries import WorkflowCommentQueryset


class WorkflowComment(TimeStampedModel, BaseCommentAbstractModel):
    """
    Stripped down version of django-contrib-comments CommentAbstractModel.
    """

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name=_("user"),
        blank=True,
        null=True,
        on_delete=models.SET_NULL,
        related_name="comments",
    )

    user_name = models.CharField(_("user's name"), max_length=50, blank=True)
    user_email = models.EmailField(_("user's email address"), blank=True)

    comment = models.TextField(_("comment"), max_length=COMMENT_MAX_LENGTH)

    # Manager
    objects = WorkflowCommentQueryset.as_manager()

    class Meta:
        ordering = ("-created",)
        verbose_name = _("comment")
        verbose_name_plural = _("comments")

    def get_user_name(self):
        if self.user:
            full_name = self.user.get_full_name()
            if full_name is not None and len(full_name) > 0:
                return full_name
            else:
                return self.user.username
        else:
            return self.user_name if len(self.user_name) > 0 else None

    def __str__(self):
        if len(self.comment) <= 50:
            return f"{self.get_user_name()}: {self.comment}"
        else:
            return f"{self.get_user_name()}: {self.comment[:50]}..."

    @classmethod
    def log_workflow_comment(cls, user, target_object, comment):
        """
        Convenience method for logging a new workflow comment in the database.

        :param user: The user that the comment should be logged as.
        :param target_object: Target object that the comment should be linked to.
        :param comment: The comment text
        :return: The newly created comment.
        """
        comment = WorkflowComment(
            content_type=ContentType.objects.get_for_model(target_object),
            object_pk=force_text(target_object.pk),
            site_id=getattr(settings, "SITE_ID", None),
            comment=comment,
        )

        if user is not None and user.is_anonymous is False:
            comment.user = user

            user_name = user.get_full_name()
            if user_name is None:
                user_name = user.username

            comment.user_name = user_name
            comment.user_email = user.email

        comment.save()
        return comment


class WorkflowLogFieldTracker(FieldTracker):
    """
    Add this field to any models that should log field-level changes as part of the workflow history.
    """

    FIELD_NAME = "change_tracker"
    pass
