from faker import Faker

from ...clients.tests.factories import IndividualClientFactory
from ...comments.models import WorkflowComment
from ...users.tests.factories import UserFactory


class TestWorkflowComment:
    def test_get_user_name(self):
        user = UserFactory.build()
        comment = WorkflowComment(user=user)

        assert comment.get_user_name() == f"{user.first_name} {user.last_name}"

    def test_get_user_name_fallback(self):
        user = UserFactory.build(first_name="", last_name="")
        comment = WorkflowComment(user=user)

        assert comment.get_user_name() == user.username

    def test_get_user_name_no_user_object(self):
        comment = WorkflowComment(user_name="John Doe")

        assert comment.get_user_name() == "John Doe"

    def test_get_user_name_none(self):
        comment = WorkflowComment()

        assert comment.get_user_name() is None

    def test_string_representation(self):
        user = UserFactory.build(first_name="John", last_name="Doe")
        comment = WorkflowComment(user=user, comment="This is a test comment.")

        assert str(comment) == "John Doe: This is a test comment."

    def test_string_representation_long(self):
        fake = Faker()
        comment_text = fake.pystr(min_chars=51, max_chars=100)
        user = UserFactory.build(first_name="John", last_name="Doe")
        comment = WorkflowComment(user=user, comment=comment_text)

        assert str(comment) == f"John Doe: {comment_text[:50]}..."

    def test_log_workflow_comment_no_user_name(self):
        user = UserFactory.create(first_name="", last_name="")
        client = IndividualClientFactory.create()

        comment = WorkflowComment.log_workflow_comment(user, client, "Test comment")
        assert comment.user_name == user.username

    def test_log_workflow_comment_no_user(self):
        client = IndividualClientFactory.create()

        comment = WorkflowComment.log_workflow_comment(None, client, "Test comment")
        assert comment.user is None
        assert comment.user_name == ""
