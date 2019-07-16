from django import template
from django.conf import settings
from django.contrib.sites.shortcuts import get_current_site
from django.urls import reverse

from django_comments.templatetags.comments import (
    RenderCommentListNode,
    CommentCountNode,
    BaseCommentNode,
)

from sharekiosk_backend.comments.models import WorkflowComment

register = template.Library()


class BaseWorkflowCommentNode(BaseCommentNode):
    def get_queryset(self, context):
        ctype, object_pk = self.get_target_ctype_pk(context)
        if not object_pk:
            return self.comment_model.objects.none()

        # Explicit SITE_ID takes precedence over request. This is also how
        # get_current_site operates.
        site_id = getattr(settings, "SITE_ID", None)
        if not site_id and ("request" in context):
            site_id = get_current_site(context["request"]).pk

        # Use custom queryset to retrieve comments for all objects related to the given client root object.
        qs = WorkflowComment.objects.for_client(object_pk, site_id)

        # The is_public and is_removed fields are implementation details of the
        # built-in comment model's spam filtering system, so they might not
        # be present on a custom comment model subclass. If they exist, we
        # should filter on them.
        field_names = [f.name for f in self.comment_model._meta.fields]
        if "user" in field_names:
            qs = qs.select_related("user")
        return qs


class RenderWorkflowCommentListNode(RenderCommentListNode, BaseWorkflowCommentNode):
    """
    Render the workflow comment list, using the client object as point of reference for retrieving comments
    attached to all of the related objects.
    """

    pass


class WorkflowCommentCountNode(CommentCountNode, BaseWorkflowCommentNode):
    """Insert a count of comments into the context."""


@register.tag
def render_workflow_comment_list(parser, token):
    """
    Render the comment list (as returned by ``{% get_comment_list %}``)
    through the ``comments/list.html`` template

    Syntax::

        {% render_comment_list for [object] %}
        {% render_comment_list for [app].[model] [object_id] %}

    Example usage::

        {% render_comment_list for event %}

    """
    return RenderWorkflowCommentListNode.handle_token(parser, token)


@register.tag
def get_workflow_comment_count(parser, token):
    """
    Gets the comment count for the given params and populates the template
    context with a variable containing that value, whose name is defined by the
    'as' clause.

    Syntax::

        {% get_comment_count for [object] as [varname]  %}
        {% get_comment_count for [app].[model] [object_id] as [varname]  %}

    Example usage::

        {% get_comment_count for event as comment_count %}
        {% get_comment_count for calendar.event event.id as comment_count %}
        {% get_comment_count for calendar.event 17 as comment_count %}

    """
    return WorkflowCommentCountNode.handle_token(parser, token)


@register.simple_tag
def get_workflow_comment_permalink(client, comment, anchor_pattern="#c%(id)s"):
    """
    Get the permalink for the comment, optionally specifying the format of the
    named anchor to be appended to the end of the URL.

    IMPORTANT: Because client objects have ForeignKey and ManyToMany relationships with other models, there is no
               explicit way of finding the root client object for a given comment. This method will generate a
               permalink using the client object's UUID, and the comment objects's id, but does not verify that
               the two instances are in fact related.

    Example::
        {% get_workflow_comment_permalink object comment "#c%(id)s-by-%(user_name)s" %}
    """
    return reverse("clients:workflow", kwargs={"uuid": client.uuid}) + (
        anchor_pattern % comment.__dict__
    )
