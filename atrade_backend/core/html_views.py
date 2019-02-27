from django.contrib.auth.mixins import LoginRequiredMixin, PermissionRequiredMixin
from django.views.generic.base import View

from .views import JsonResultResponse


class HTMLFragmentView(
    LoginRequiredMixin, PermissionRequiredMixin, View
):
    """
    Secured base class for views that return HTML fragments that can be injected directly into templates that were
    rendered by other views.

    Typically only useful as part of a reactive user interface strategy that relies on using templatetags provided by
    3rd party Django packages: i.e. use an AJAX call to this view to get the rendered HTML, and inject it directly
    into the template DOM using jQuery.
    """

    success = False
    message = None
    html_fragment = ""

    def _get_html_fragment(self, request, *args, **kwargs):
        raise NotImplementedError(
            "No implementation provided for getting the HTML fragment."
        )

    def get(self, request, *args, **kwargs):
        self.html_fragment = self._get_html_fragment(request, *args, **kwargs)

        return JsonResultResponse(self.success, self.message, self.html_fragment)

    def post(self, request, *args, **kwargs):
        self.html_fragment = self._get_html_fragment(request, *args, **kwargs)

        return JsonResultResponse(self.success, self.message, self.html_fragment)

    class Meta:
        abstract = True
