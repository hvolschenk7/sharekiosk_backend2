import importlib

from django.conf import settings
from django.contrib.auth.mixins import LoginRequiredMixin, PermissionRequiredMixin
from django.http import Http404
from django.template import Context
from django.template.context import _builtin_context_processors
from django.views.generic.base import View
from django_filters.views import FilterView
from django_tables2 import SingleTableMixin

from sharekiosk_backend.core import utils
from .views import JsonResultResponse
from django.utils.translation import ugettext_lazy as _


class HTMLFragmentView(LoginRequiredMixin, PermissionRequiredMixin, View):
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


class HTMLTableView(HTMLFragmentView, SingleTableMixin, FilterView):
    """
    A view that can be used to filter a table, and dynamically render the table using
    django-tables2.
    """

    def _run_context_processors(self, request, context):
        """
        Run through all of the configured context processors to ensure that the context is populated
        with default parameters (especially 'user' and 'perms') so that these can be accessed in the
        HTML fragment's template.

        :param request: The current request
        :param context: The context that has been generated so far
        """
        # TODO: Is there a Django-standard way of rendering the template with this context instead?
        context_processors = settings.TEMPLATES[0]["OPTIONS"]["context_processors"]
        context_processors += _builtin_context_processors

        for context_processor in context_processors:

            mod_name, func_name = context_processor.rsplit(".", 1)
            module = importlib.import_module(mod_name)
            func = getattr(module, func_name)
            context.update(func(request))

    def _get_html_fragment(self, request, *args, **kwargs):
        filterset_class = self.get_filterset_class()
        self.filterset = self.get_filterset(filterset_class)

        if (
            not self.filterset.is_bound
            or self.filterset.is_valid()
            or not self.get_strict()
        ):
            self.object_list = self.filterset.qs
        else:
            self.object_list = self.filterset.queryset.none()

        context = self.get_context_data(
            filter=self.filterset, object_list=self.object_list
        )

        self._run_context_processors(request, context)

        allow_empty = self.get_allow_empty()

        if not allow_empty:
            # When pagination is enabled and object_list is a queryset,
            # it's better to do a cheap query than to load the unpaginated
            # queryset in memory.
            if self.get_paginate_by(self.object_list) is not None and hasattr(
                self.object_list, "exists"
            ):
                is_empty = not self.object_list.exists()
            else:
                is_empty = not self.object_list
            if is_empty:
                raise Http404(
                    _("Empty list and '%(class_name)s.allow_empty' is False.")
                    % {"class_name": type(self).__name__}
                )
        fragment = utils.get_django_tables2_html(Context(dict_=context), request)
        self.success = True
        self.message = f"Retrieved {len(self.object_list)} record(s)."

        return fragment
