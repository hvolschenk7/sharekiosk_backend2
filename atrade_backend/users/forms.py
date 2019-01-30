from allauth.account import app_settings
from allauth.account.adapter import get_adapter
from allauth.account.forms import ResetPasswordForm, default_token_generator
from allauth.account.utils import user_pk_to_url_str, user_username
from allauth.utils import build_absolute_uri
from django.contrib.auth import get_user_model, forms
from django.contrib.sites.shortcuts import get_current_site
from django.core.exceptions import ValidationError
from django.utils.translation import ugettext_lazy as _
from django.urls import reverse

from atrade_backend.clickatell import utils

User = get_user_model()


class UserChangeForm(forms.UserChangeForm):
    class Meta(forms.UserChangeForm.Meta):
        model = User


class UserCreationForm(forms.UserCreationForm):

    error_message = forms.UserCreationForm.error_messages.update(
        {"duplicate_username": _("This username has already been taken.")}
    )

    class Meta(forms.UserCreationForm.Meta):
        model = User

    def clean_username(self):
        username = self.cleaned_data["username"]

        try:
            User.objects.get(username=username)
        except User.DoesNotExist:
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
            return f"{request.data['password_reset_url']}".replace("%s", f"{uidb36}-{key}")
        except KeyError:
            path = reverse("account_reset_password_from_key", kwargs=dict(uidb36=uidb36, key=key))
            return build_absolute_uri(request, path)

    def save(self, request, **kwargs):
        current_site = get_current_site(request)
        email = self.cleaned_data["email"]
        token_generator = kwargs.get("token_generator",
                                     default_token_generator)

        for user in self.users:

            uidb36 = user_pk_to_url_str(user)
            temp_key = token_generator.make_token(user)

            # Send the password reset email
            url = self.get_password_reset_url(request, uidb36, temp_key)

            context = {"current_site": current_site,
                       "user": user,
                       "password_reset_url": url,
                       "request": request}

            if app_settings.AUTHENTICATION_METHOD \
                    != app_settings.AuthenticationMethod.EMAIL:
                context['username'] = user_username(user)

            get_adapter(request).send_mail(
                'account/email/password_reset_key',
                email,
                context)

            for client in user.clients.all():
                utils.send_text_message(
                    client,
                    "A-Trade: A password reset has been requested on your account. If you did not request this "
                    "change or suspect any fraud please call the A-Trade service desk."
                )

        return self.cleaned_data["email"]
