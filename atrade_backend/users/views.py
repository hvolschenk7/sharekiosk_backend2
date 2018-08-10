from django.contrib.auth import get_user_model
from django.contrib.auth.mixins import LoginRequiredMixin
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
        verbose_name="User", linkify=("users:detail", [A("username")])
    )

    last_login = columns.DateColumn(short=False)
    created = columns.DateColumn(short=False, verbose_name="Joined")


class UserDetailView(LoginRequiredMixin, DetailView):

    model = User
    slug_field = "username"
    slug_url_kwarg = "username"


user_detail_view = UserDetailView.as_view()


class UserListView(LoginRequiredMixin, SearchableListMixin, SingleTableView):
    search_fields = ["username", "email"]
    model = User
    slug_field = "username"
    slug_url_kwarg = "username"

    table_class = UserTable


user_list_view = UserListView.as_view()


class UserUpdateView(LoginRequiredMixin, UpdateView):

    model = User
    fields = [
        "security_question",
        "security_answer",
        "is_active",
        "force_password_reset",
    ]

    def get_success_url(self):
        return reverse("users:detail", kwargs={"username": self.request.user.username})

    def get_object(self):
        return User.objects.get(username=self.request.user.username)


user_update_view = UserUpdateView.as_view()


class UserRedirectView(LoginRequiredMixin, RedirectView):

    permanent = False

    def get_redirect_url(self):
        return reverse("users:detail", kwargs={"username": self.request.user.username})


user_redirect_view = UserRedirectView.as_view()
