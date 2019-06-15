from django.db import connection
from django.views.generic import TemplateView


class AboutView(TemplateView):
    template_name = "pages/about.html"

    def get_context_data(self, **kwargs):
        kwargs = super().get_context_data(**kwargs)
        kwargs["broker"] = connection.tenant

        return kwargs


about_view = AboutView.as_view()
