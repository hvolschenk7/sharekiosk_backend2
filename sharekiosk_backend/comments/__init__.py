default_app_config = "sharekiosk_backend.comments.apps.WorkflowCommentsAppConfig"


def get_model():
    from .models import WorkflowComment

    return WorkflowComment


def get_form():
    from .forms import WorkflowCommentForm

    return WorkflowCommentForm
