import os
import logging
from typing import Optional, Any
from urllib.parse import urlparse

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.core.exceptions import PermissionDenied, SuspiciousOperation
from django.core.files.storage import default_storage
from django.core.serializers.json import DjangoJSONEncoder
from django.db import connection
from django.http import HttpResponseRedirect, Http404
from django.views.generic.base import ContextMixin, View
from django.views.generic.edit import ModelFormMixin
from django.http import JsonResponse
from rest_framework import exceptions
from rest_framework.response import Response
from rest_framework.views import set_rollback
from django_sendfile import sendfile

from .forms import NestedModelForm


logger = logging.getLogger(__name__)


class NestedFormView(ModelFormMixin):
    """ View containing one or more nested forms. """

    @property
    def success_message(self):
        return f"{self.model._meta.verbose_name.capitalize()} saved!"

    @property
    def error_message(self):
        return (
            f"Error saving {self.model._meta.verbose_name.capitalize()} "
            "- please review validation errors for details."
        )

    def get_forms(self, read_only=False):
        """
        Starting at the parent form instance, try to instantiate each nested form recursively.
        """
        form_kwargs = self.get_form_kwargs()
        form_kwargs["read_only"] = read_only

        # Get parent form
        form = self.form_class(**form_kwargs)

        return form.get_nested_forms(**form_kwargs)

    def get_context_data(self, **kwargs):
        """Add all forms to the context """

        # We need to replicate a lot of the logic of the parent
        # classes here to avoid the call to FormMixin.get_context_data.
        # This prevents the unnecessary call to 'get_form' which would
        # add 'form' to the context.
        if self.object:
            kwargs["object"] = self.object
            context_object_name = self.get_context_object_name(self.object)
            if context_object_name:
                kwargs[context_object_name] = self.object

        if "view" not in kwargs:
            kwargs["view"] = self
        if self.extra_context is not None:
            kwargs.update(self.extra_context)

        if "forms" not in kwargs:
            kwargs["forms"] = self.get_forms()

        return kwargs

    def post(self, request, *args, **kwargs):
        self.request = request
        forms = self.get_forms()

        # Run through all of the form validations so that the
        # error dictionaries are populated
        forms_valid = all(form.is_valid() for form in forms.values())
        if not forms_valid:
            return self.forms_invalid(forms)

        return self.forms_valid(forms)

    def form_invalid(self, form):
        raise NotImplementedError(
            "Please use 'forms_invalid' instead for MultiFormViews"
        )

    def forms_invalid(self, forms):
        """If the forms are invalid, render the invalid forms."""
        messages.error(self.request, self.error_message)

        return self.render_to_response(self.get_context_data(forms=forms))

    def form_valid(self, form):
        raise NotImplementedError("Please use 'forms_valid' instead for MultiFormViews")

    def forms_valid(self, forms):
        """If the forms are valid, save the associated models."""
        self.object = NestedModelForm.save_forms(forms)
        messages.success(self.request, self.success_message)

        return HttpResponseRedirect(self.get_success_url())


class JsonResultResponse(JsonResponse):
    """
    A simple wrapper around the standard JsonResponse. Provides a predictable response structure that also indicates
    whether the call was successful or not, and contains a user-friendly message that can be displayed on-screen.
    """

    def __init__(
        self,
        success: bool,
        message: str,
        data: Optional[Any] = None,
        encoder=DjangoJSONEncoder,
        safe=True,
        json_dumps_params=None,
        **kwargs,
    ):
        """
        Given the input parameters, return a new JsonResponse.

        :param success: Whether the request was successful or not (True / False).
        :param message: A user-friendly application message that can be shown on-screen.
        :param data: The actual result of the response. Must be a serializable dictionary.
        :return: A response structure containing the above parameters.
        """
        if data is None:
            data = {}

        super().__init__(
            data={"success": success, "message": message, "data": data},
            encoder=encoder,
            safe=safe,
            json_dumps_params=json_dumps_params,
            **kwargs,
        )

        # AJAX support: Allow response to be shared with requests originating from browsers at the white-listed origins
        # See: http://www.html5rocks.com/en/tutorials/cors/
        # See: https://developer.mozilla.org/en-US/docs/Web/HTTP/Headers/Access-Control-Allow-Origin
        broker = connection.tenant

        self[
            "Access-Control-Allow-Origin"
        ] = broker.trading_url  # Only allow access from broker's trading portal.
        self["Access-Control-Allow-Credentials"] = True
        self["Access-Control-Allow-Methods"] = ["GET"]
        self["Access-Control-Max-Age"] = "3600"
        self[
            "Access-Control-Allow-Headers"
        ] = "Content-Type, Accept, X-Requested-With, remember-me"
        self["Vary"] = "Origin"


def exception_handler(exc, context):
    """
    Wraps rest_framework.views.exception_handler into a rest_framework.response.Response that
    simulates JsonResultResponse.

    This allows the client to check for success, obtain a useful error message with the request URL,
    and exception status codes and details.
    """

    if isinstance(exc, SuspiciousOperation):
        # Don't handle suspicious operation exception.
        # We want these to propagate and trigger a Sentry notification.
        raise exc

    data = {
        "success": False,
        "message": f"Error while processing request {context['request'].build_absolute_uri()}.",
        "data": {"detail": f"{str(type(exc).__name__)}:{str(exc)}."},
    }

    if isinstance(exc, Http404):
        exc = exceptions.NotFound(str(exc))

    elif isinstance(exc, PermissionDenied):
        exc = exceptions.PermissionDenied(str(exc))

    if isinstance(exc, exceptions.APIException):
        headers = {}
        if getattr(exc, "auth_header", None):
            headers["WWW-Authenticate"] = exc.auth_header
        if getattr(exc, "wait", None):
            headers["Retry-After"] = "%d" % exc.wait

        data["data"] = {"status_code": exc.status_code, "detail": str(exc.detail)}

        set_rollback()

        logger.exception(exc)

        return Response(data, status=exc.status_code, headers=headers)

    logger.exception(exc)

    return Response(data)


class BackNavigationMixin(ContextMixin):
    """
    Mixin class for keeping track of the URL that should be used when a 'Back' button is clicked.

    """

    query_string = False

    def get_back_url(self, *args, **kwargs):
        """
        Get the URL for going 'back' to the previous logical screen.

        The URL is looked up in the following order:

        1. as part of a 'back_url' parameter on the current request
        2. via a 'back_url' that was sent as part of a form; or
        3. the HTTP_REFERER (fallback)

        :return: The URL if defined, or None otherwise.
        """
        back_url = self.request.GET.get("back_url")

        if back_url is None:
            try:
                back_url = self.request.POST["back_url"]
            except KeyError:
                back_url = self.request.META.get("HTTP_REFERER")

        if back_url is None:
            return None

        o = urlparse(back_url)
        path = o.path

        if self.query_string is True:
            path = f"{path}?{o.query}"

        return path

    def get_context_data(self, **kwargs):
        back_url = self.get_back_url()

        if back_url is not None:
            self.extra_context = {"back_url": self.get_back_url()}

        return super().get_context_data(**kwargs)


def check_if_file_exists(path):
    """
    Checks if the file path exists and returns a normalized file system path
    Parameters
    ----------
    path

    Returns
    -------
    Normalized file system path
    """
    # Django tenants removed default save to public dir - this ensures backward compatibility for already saved files
    possible_file_paths = [
        os.path.join(default_storage.location, path),
        os.path.join(default_storage.location, connection.schema_name, path),
        os.path.join(default_storage.location, "public", path)
    ]
    for path in possible_file_paths:
        if os.path.exists(path):
            # Create filesystem path, removing duplicate slashes
            normalized_path = os.path.normpath(path)
            return normalized_path
    return None


class MediaView(LoginRequiredMixin, UserPassesTestMixin, View):
    """
    A wrapper that can be used to check the permissions for retrieving files in MEDIA_ROOT without having to
    actually serve the files with Django.

    Based on https://github.com/johnsensible/django-sendfile
    """

    def test_func(self):
        return self.request.user.is_staff

    def get(self, request, file_path):

        full_path = check_if_file_exists(file_path)

        if full_path is None: # Handle if the file path does not exist.
            raise Http404("The requested file does not exist")

        return sendfile(request, full_path)


media_view = MediaView.as_view()
