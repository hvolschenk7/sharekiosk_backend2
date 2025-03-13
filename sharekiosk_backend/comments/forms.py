from django import forms
from django.conf import settings
from django.contrib.contenttypes.models import ContentType
from django.utils.encoding import force_str as force_text
from django_comments.forms import CommentSecurityForm

from sharekiosk_backend.comments.models import WorkflowComment
from . import get_model


class WorkflowCommentForm(CommentSecurityForm, forms.ModelForm):
    """
    Stripped-down version of the django-contrib-comments comment form.
    """

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        # Set dimensions of textarea used to enter comment text on screen.
        comment_field = self.fields["comment"]
        comment_field.widget.attrs["cols"] = 75
        comment_field.widget.attrs["rows"] = 5

    class Meta:
        model = WorkflowComment
        fields = ["comment"]

    def get_comment_object(self, site_id=None):
        """
        Return a new (unsaved) comment object based on the information in this
        form. Assumes that the form is already validated and will throw a
        ValueError if not.

        Does not set any of the fields that would come from a Request object
        (i.e. ``user`` or ``ip_address``).
        """
        if not self.is_valid():
            raise ValueError("get_comment_object may only be called on valid forms")

        CommentModel = self.get_comment_model()
        new_comment = CommentModel(**self.get_comment_create_data(site_id=site_id))
        new_comment = self.check_for_duplicate_comment(new_comment)

        return new_comment

    def get_comment_model(self):
        """
        Get the comment model to create with this form.
        """
        return get_model()

    def get_comment_create_data(self, site_id=None):
        """
        Returns the dict of data to be used to create a comment.
        """
        return dict(
            content_type=ContentType.objects.get_for_model(self.target_object),
            object_pk=force_text(self.target_object._get_pk_val()),
            comment=self.cleaned_data["comment"],
            site_id=site_id or getattr(settings, "SITE_ID", None),
        )

    def check_for_duplicate_comment(self, new_comment):
        """
        Check that a submitted comment isn't a duplicate. This might be caused
        by someone posting a comment twice. If it is a dup, silently return the *previous* comment.
        """
        possible_duplicates = (
            self.get_comment_model()
            ._default_manager.using(self.target_object._state.db)
            .filter(
                content_type=new_comment.content_type, object_pk=new_comment.object_pk
            )
        )
        for existing_comment in possible_duplicates:
            if (
                existing_comment.created.date() == new_comment.created.date()
                and existing_comment.comment == new_comment.comment
            ):
                return existing_comment

        return new_comment
