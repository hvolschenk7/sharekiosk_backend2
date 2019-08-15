from allauth.account import app_settings
from allauth.account.adapter import get_adapter
from allauth.account.forms import (
    ResetPasswordForm,
    default_token_generator,
    SignupForm as AllAuthSignupForm,
)
from allauth.account.utils import user_pk_to_url_str, user_username
from allauth.utils import build_absolute_uri
from django.contrib.auth import get_user_model, forms
from django.core.exceptions import ValidationError
from django.db import connection
from django.utils.translation import ugettext_lazy as _
from django.urls import reverse

from sharekiosk_backend.clickatell import tasks
from sharekiosk_backend.users.utils import setup_user_email

User = get_user_model()


class UserChangeForm(forms.UserChangeForm):
    class Meta(forms.UserChangeForm.Meta):
        model = get_user_model()

    def clean_username(self):
        return self.cleaned_data["username"].lower()  # Always convert to lowercase


class UserCreationForm(forms.UserCreationForm):

    error_message = forms.UserCreationForm.error_messages.update(
        {"duplicate_username": _("This username has already been taken.")}
    )

    class Meta(forms.UserCreationForm.Meta):
        model = get_user_model()

    def clean_username(self):
        username = self.cleaned_data["username"].lower()

        try:
            get_user_model().objects.get(username=username)
        except get_user_model().DoesNotExist:
            return username

        raise ValidationError(self.error_messages["duplicate_username"])


class ResetUserPasswordForm(ResetPasswordForm):
    """
    Overrides django-allauth's 'ResetPasswordForm' to allow the reset url that is emailed to users to be
    configured. This makes it possible to also use this form as part of REST API's for external clients.
    """

    def get_password_reset_url(self, request, uidb36, key):
        try:
            # Check if a password_reset_url has been provided. This will usually be the case for API-based invocations
            # of the form as the reset link will need to be processed on the frontend side.
            return f"{request.data['password_reset_url']}".replace(
                "%s", f"{uidb36}-{key}"
            )
        except (AttributeError, KeyError):
            path = reverse(
                "account_reset_password_from_key", kwargs=dict(uidb36=uidb36, key=key)
            )
            return build_absolute_uri(request, path)

    def save(self, request, **kwargs):
        email = self.cleaned_data["email"]
        token_generator = kwargs.get("token_generator", default_token_generator)
        broker = connection.tenant

        for user in self.users:

            uidb36 = user_pk_to_url_str(user)
            temp_key = token_generator.make_token(user)

            # Send the password reset email
            url = self.get_password_reset_url(request, uidb36, temp_key)

            context = {
                "broker": connection.tenant,
                "user": user,
                "password_reset_url": url,
                "request": request,
            }

            if (
                app_settings.AUTHENTICATION_METHOD
                != app_settings.AuthenticationMethod.EMAIL
            ):
                context["username"] = user_username(user)

            get_adapter(request).send_mail(
                "account/email/password_reset_key", email, context
            )

            for client in user.clients.all():
                tasks.send_text_message.send(
                    client.id,
                    f"{broker.name} service desk: A password reset has been requested on your account.\n\nIf you "
                    f"did not request this change or suspect fraud then please dial "
                    f"{broker.support_phone} for assistance.",
                )

        return self.cleaned_data["email"]


class SignupForm(AllAuthSignupForm):
    def save(self, request):
        """
        Based on allauth.account.form.SignupForm. The only change is the call to the custom 'setup_user_email' method.

        """
        adapter = get_adapter(request)
        user = adapter.new_user(request)
        adapter.save_user(request, user, self)
        self.custom_signup(request, user)

        # TODO: Move into adapter `save_user` ?
        setup_user_email(request, user, [])

        return user
