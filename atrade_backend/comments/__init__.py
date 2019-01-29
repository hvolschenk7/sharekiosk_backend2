default_app_config = "atrade_backend.comments.apps.WorkflowCommentsAppConfig"


def get_model():
    from .models import WorkflowComment

    return WorkflowComment


def get_form():
    from .forms import WorkflowCommentForm

    return WorkflowCommentForm
