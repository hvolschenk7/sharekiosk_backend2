from atrade_backend.users.forms import UserCreationForm, UserChangeForm
from atrade_backend.users.tests.factories import UserFactory


class TestUserChangeForm:
    def test_clean_username_converts_to_lowercase(self):
        # A user with proto_user params does not exist yet.
        proto_user = UserFactory.build(
            username="CaSeInSeNsItIvE"
        )

        form = UserChangeForm(
            {
                "username": proto_user.username,
                "email": proto_user.email,
                "password1": proto_user._password,
                "password2": proto_user._password,
                "timezone": "Africa/Johannesburg",
            }
        )

        assert form.is_valid()
        assert form.clean_username() == proto_user.username.lower()


class TestUserCreationForm:
    def test_clean_username(self):
        # A user with proto_user params does not exist yet.
        proto_user = UserFactory.build()

        form = UserCreationForm(
            {
                "username": proto_user.username,
                "password1": proto_user._password,
                "password2": proto_user._password,
            }
        )

        assert form.is_valid()
        assert form.clean_username() == proto_user.username

        # Creating a user.
        form.save()

        # The user with proto_user params already exists,
        # hence cannot be created.
        form = UserCreationForm(
            {
                "username": proto_user.username,
                "password1": proto_user._password,
                "password2": proto_user._password,
            }
        )

        assert not form.is_valid()
        assert len(form.errors) == 1
        assert "username" in form.errors

    def test_clean_username_converts_to_lowercase(self):
        # A user with proto_user params does not exist yet.
        proto_user = UserFactory.build(
            username="CaSeInSeNsItIvE"
        )

        form = UserCreationForm(
            {
                "username": proto_user.username,
                "password1": proto_user._password,
                "password2": proto_user._password,
            }
        )

        assert form.is_valid()
        assert form.clean_username() == proto_user.username.lower()

    def test_clean_username_does_case_insensitive_user_lookup(self):
        UserFactory.create(
            username="caseinsensitive"
        )

        proto_user = UserFactory.build(
            username="CaSeInSeNsItIvE"  # Try to create another user with the same username
        )

        form = UserCreationForm(
            {
                "username": proto_user.username,
                "password1": proto_user._password,
                "password2": proto_user._password,
            }
        )

        assert not form.is_valid()
