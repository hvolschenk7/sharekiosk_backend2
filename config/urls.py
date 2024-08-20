from django.conf import settings
from django.urls import include, path
from django.contrib import admin
from django.views.generic import RedirectView
from django.views import defaults as default_views

from sharekiosk_backend.core import error_views
from sharekiosk_backend.views import about_view

urlpatterns = [
    path("", RedirectView.as_view(pattern_name="dashboards:overview"), name="home"),
    path("about/", about_view, name="about"),
    # Django Admin, use {% url 'admin:index' %}
    path("admin/", include("admin_honeypot.urls", namespace="admin_honeypot")),
    path(settings.ADMIN_URL, admin.site.urls),
    # User management
    path("users/", include("sharekiosk_backend.users.urls", namespace="users")),
    path("accounts/", include("allauth.urls")),
    # Your stuff: custom urls includes go here
    path("clients/", include("sharekiosk_backend.clients.urls", namespace="clients")),
    path("comments/", include("django_comments.urls")),
    path(
        "clickatell/",
        include("sharekiosk_backend.clickatell.urls", namespace="clickatell"),
    ),
    path("explorer/", include("explorer.urls")),
    path(
        "dashboards/",
        include("sharekiosk_backend.dashboards.urls", namespace="dashboards"),
    ),
    path("encumbrances/", include("sharekiosk_backend.encumbrances.urls", namespace="encumbrances")),
    path("prelists/", include("sharekiosk_backend.prelist.urls", namespace="prelists")),
    path(
        "registry/", include("sharekiosk_backend.registry.urls", namespace="registry")
    ),
    path(
        "sumsub_integration/", include("sharekiosk_backend.sumsub_integration.urls", namespace="sumsub_integration")
    ),
    path("market/", include("sharekiosk_backend.market.urls", namespace="market")),
    path("fees/", include("sharekiosk_backend.fees.urls", namespace="fees")),
    path("media/", include("sharekiosk_backend.core.urls", namespace="core")),
]

handler403 = "sharekiosk_backend.core.error_views.permission_denied"
handler404 = "sharekiosk_backend.core.error_views.page_not_found"
handler500 = "sharekiosk_backend.core.error_views.server_error"

if settings.DEBUG:
    # This allows the error pages to be debugged during development, just visit
    # these url in browser to see how these error pages look like.
    urlpatterns += [
        path(
            "400/",
            default_views.bad_request,
            kwargs={"exception": Exception("Bad Request!")},
        ),
        path(
            "403/",
            error_views.permission_denied,
            kwargs={"exception": Exception("Permission Denied")},
        ),
        path(
            "404/",
            error_views.page_not_found,
            kwargs={"exception": Exception("Page not Found")},
        ),
        path("500/", error_views.server_error),
    ]
    if "debug_toolbar" in settings.INSTALLED_APPS:
        import debug_toolbar

        urlpatterns = [path("__debug__/", include(debug_toolbar.urls))] + urlpatterns

admin.site.site_header = "ShareKiosk Backend Administration"
