from django.conf import settings
from django.contrib.contenttypes.models import ContentType
from django.urls import reverse
from django.utils.encoding import force_text
from django_comments.managers import CommentManager
from model_utils.models import TimeStampedModel
from django_comments.abstracts import BaseCommentAbstractModel, COMMENT_MAX_LENGTH
from django.db import models
from django.utils.translation import ugettext_lazy as _


class WorkflowComment(TimeStampedModel, BaseCommentAbstractModel):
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
    objects = CommentManager()

    class Meta:
        ordering = ("-created",)
        verbose_name = _("comment")
        verbose_name_plural = _("comments")

    def get_user_name(self):
        if self.user:
            return self.user.get_full_name()
        else:
            return self.user_name

    def __str__(self):
        return f"{self.user.get_username()}: {self.comment[:50]}..."

    def get_content_object_url(self):
        """
        Get a URL suitable for redirecting to the content object.
        """
        # TODO: Remove hard-coding to 'clients' objects. django_comments uses the 'get_absolute_url' method of
        # the object (via django.contrib.contenttypes.views.shortcut) that the comment is linked to. Need to find
        # a way to redirect to the 'workflow' detail view even though the comment is attached to a 'client'.
        # return reverse(
        #     "comments-url-redirect",
        #     args=(self.content_type_id, self.object_pk)
        # )
        return reverse("clients:workflow", kwargs={"uuid": self.content_object.uuid})

    def get_absolute_url(self, anchor_pattern="#c%(id)s"):
        return self.get_content_object_url() + (anchor_pattern % self.__dict__)

    def get_as_text(self):
        """
        Return this comment as plain text.  Useful for emails.
        """
        return _(
            f"Posted by {self.user.get_username()} at {self.created}\n\n{self.comment}\n\n"
            f"http://{self.site.domain}{self.get_absolute_url()}"
        )

    @classmethod
    def log_workflow_comment(cls, request, target_object, comment):
        WorkflowComment(
            content_type=ContentType.objects.get_for_model(target_object),
            object_pk=force_text(target_object.pk),
            site_id=getattr(settings, "SITE_ID", None),
            user=request.user,
            user_name=request.user.get_full_name(),
            user_email=request.user.email,
            comment=comment,
        ).save()
