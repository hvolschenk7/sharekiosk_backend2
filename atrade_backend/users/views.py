from django.contrib.auth import get_user_model
from django.contrib.auth.mixins import LoginRequiredMixin, PermissionRequiredMixin
from django.urls import reverse
from django.views.generic import DetailView, RedirectView, UpdateView
from django_tables2 import SingleTableView, tables, columns, A
from extra_views import SearchableListMixin

User = get_user_model()


class UserTable(tables.Table):
    class Meta:
        model = User
        fields = ["username", "email", "last_login", "created"]
        sequence = ("username", "email", "last_login", "created")

    username = columns.Column(
        verbose_name="User", linkify=("users:detail", [A("uuid")])
    )

    last_login = columns.DateColumn(short=False)
    created = columns.DateColumn(short=False, verbose_name="Joined")


class UserView(LoginRequiredMixin, PermissionRequiredMixin):
    permission_required = "users.view_user"

    model = User
    slug_field = "uuid"
    slug_url_kwarg = "uuid"


class UserDetailView(UserView, DetailView):
    pass


user_detail_view = UserDetailView.as_view()


class UserListView(UserView, SearchableListMixin, SingleTableView):
    ordering = "username"
    search_fields = ["username", "email", "first_name", "last_name"]

    table_class = UserTable


user_list_view = UserListView.as_view()


class UserUpdateView(UserView, UpdateView):

    permission_required = "users.change_user"
    fields = [
        "first_name",
        "last_name",
        "security_question",
        "security_answer",
        "is_active",
        "force_password_reset",
        "timezone",
    ]


user_update_view = UserUpdateView.as_view()


class UserRedirectView(LoginRequiredMixin, RedirectView):

    permanent = False

    def get_redirect_url(self):
        return reverse("users:detail", kwargs={"uuid": self.request.user.uuid})


user_redirect_view = UserRedirectView.as_view()
