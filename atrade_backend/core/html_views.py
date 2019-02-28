from django.contrib.auth.mixins import LoginRequiredMixin, PermissionRequiredMixin
from django.http import Http404
from django.template import Context
from django.views.generic.base import View
from django_filters.views import FilterView
from django_tables2 import SingleTableMixin

from atrade_backend.core import utils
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


class HTMLTableView(HTMLFragmentView, SingleTableMixin, FilterView):
    """
    A view that can be used to filter a table, and dynamically render the table using
    django-tables2.
    """

    def _get_html_fragment(self, request, *args, **kwargs):
        filterset_class = self.get_filterset_class()
        self.filterset = self.get_filterset(filterset_class)

        if not self.filterset.is_bound or self.filterset.is_valid() or not self.get_strict():
            self.object_list = self.filterset.qs
        else:
            self.object_list = self.filterset.queryset.none()

        context = self.get_context_data(
            filter=self.filterset, object_list=self.object_list
        )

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
                    % {"class_name": self.__class__.__name__}
                )
        fragment = utils.get_django_tables2_html(Context(dict_=context), request)
        self.success = True
        self.message = f"Retrieved {len(self.object_list)} records."

        return fragment
