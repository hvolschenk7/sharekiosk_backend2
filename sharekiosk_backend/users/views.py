from allauth.account.forms import AddEmailForm
from allauth.account.views import _ajax_response, AjaxCapableProcessFormViewMixin
from allauth.utils import get_form_class
from django.contrib.auth import get_user_model
from django.contrib.auth.mixins import LoginRequiredMixin, PermissionRequiredMixin
from django.db.models import Q
from django.urls import reverse
from django.views.generic import DetailView, RedirectView, UpdateView, FormView
from django_tables2 import SingleTableView, tables, columns, A
from extra_views import SearchableListMixin
from django.contrib import messages

from django.http import HttpResponseRedirect
from allauth.account import signals, app_settings
from allauth.account.adapter import get_adapter
from allauth.account.models import EmailAddress

from sharekiosk_backend.users.utils import sync_user_email_address_primary

from ..filter import get_filtered_data, filtered_clients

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

    def get_queryset(self):
        qs = User.objects.all().order_by("-modified")
        query = self.get_search_query()
        if self.request.user.accessgroup_set.exists():
            qs = get_filtered_data(self.request.user, User, None, None, "clients")
            qs = qs.order_by("-modified")
        if query:
            queries = [
                Q(username__icontains=query) | Q(email__icontains=query) | Q(first_name__icontains=query) |
                Q(last_name__icontains=query)
            ]
            query_ = queries.pop()

            for item in queries:
                query_ |= item

            qs = qs.filter(
                query_
            )
        return qs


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


class UserEmailView(UserView, DetailView, AjaxCapableProcessFormViewMixin, FormView):
    """
    Copy of django-allauth's 'EmailView'.

    The only change is the ability to pass a user UUID to be edited, instead of the currently
    logged in user (request.user)
    """

    permission_required = "users.change_user"

    template_name = "account/email." + app_settings.TEMPLATE_EXTENSION
    form_class = AddEmailForm

    def get_success_url(self):
        return reverse("users:email", kwargs={"uuid": self.object.uuid})

    def get_form_class(self):
        return get_form_class(app_settings.FORMS, "add_email", self.form_class)

    def dispatch(self, request, *args, **kwargs):
        # Ensure that django-allauth email address is always set before rendering the view.
        self.object = self.get_object()

        sync_user_email_address_primary(self.object)
        return super().dispatch(request, *args, **kwargs)

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["user"] = self.get_object()

        return kwargs

    def form_valid(self, form):
        email_address = form.save(self.request)
        get_adapter(self.request).add_message(
            self.request,
            messages.INFO,
            "account/messages/" "email_confirmation_sent.txt",
            {"email": form.cleaned_data["email"]},
        )
        signals.email_added.send(
            sender=type(self.get_object()),
            request=self.request,
            user=self.get_object(),
            email_address=email_address,
        )
        return super().form_valid(form)

    def post(self, request, *args, **kwargs):
        res = None
        if "action_add" in request.POST:
            res = super().post(request, *args, **kwargs)

        elif request.POST.get("email"):
            if "action_send" in request.POST:
                res = self._action_send(request)

            elif "action_remove" in request.POST:
                res = self._action_remove(request)

            elif "action_primary" in request.POST:
                res = self._action_primary(request)

            res = res or HttpResponseRedirect(self.get_success_url())
            # Given that we bypassed AjaxCapableProcessFormViewMixin,
            # we'll have to call invoke it manually...
            res = _ajax_response(request, res, data=self._get_ajax_data_if())
        else:
            # No email address selected
            res = HttpResponseRedirect(self.get_success_url())
            res = _ajax_response(request, res, data=self._get_ajax_data_if())
        return res

    def _action_send(self, request, *args, **kwargs):
        email = request.POST["email"]
        try:
            email_address = EmailAddress.objects.get(
                user=self.get_object(), email=email
            )
            get_adapter(request).add_message(
                request,
                messages.INFO,
                "account/messages/" "email_confirmation_sent.txt",
                {"email": email},
            )
            email_address.send_confirmation(request)
            return HttpResponseRedirect(self.get_success_url())
        except EmailAddress.DoesNotExist:
            pass

    def _action_remove(self, request, *args, **kwargs):
        email = request.POST["email"]
        try:
            email_address = EmailAddress.objects.get(
                user=self.get_object(), email=email
            )
            if email_address.primary:
                get_adapter(request).add_message(
                    request,
                    messages.ERROR,
                    "account/messages/" "cannot_delete_primary_email.txt",
                    {"email": email},
                )
            else:
                email_address.delete()
                signals.email_removed.send(
                    sender=type(self.get_object()),
                    request=request,
                    user=self.get_object(),
                    email_address=email_address,
                )
                get_adapter(request).add_message(
                    request,
                    messages.SUCCESS,
                    "account/messages/email_deleted.txt",
                    {"email": email},
                )
                return HttpResponseRedirect(self.get_success_url())
        except EmailAddress.DoesNotExist:
            pass

    def _action_primary(self, request, *args, **kwargs):
        email = request.POST["email"]
        try:
            email_address = EmailAddress.objects.get_for_user(
                user=self.get_object(), email=email
            )
            # Not primary=True -- Slightly different variation, don't
            # require verified unless moving from a verified
            # address. Ignore constraint if previous primary email
            # address is not verified.
            if (
                not email_address.verified
                and EmailAddress.objects.filter(
                user=self.get_object(), verified=True
            ).exists()
            ):
                get_adapter(request).add_message(
                    request,
                    messages.ERROR,
                    "account/messages/" "unverified_primary_email.txt",
                )
            else:
                # Sending the old primary address to the signal
                # adds a db query.
                try:
                    from_email_address = EmailAddress.objects.get(
                        user=self.get_object(), primary=True
                    )
                except EmailAddress.DoesNotExist:
                    from_email_address = None
                email_address.set_as_primary()
                get_adapter(request).add_message(
                    request, messages.SUCCESS, "account/messages/primary_email_set.txt"
                )
                signals.email_changed.send(
                    sender=type(self.get_object()),
                    request=request,
                    user=self.get_object(),
                    from_email_address=from_email_address,
                    to_email_address=email_address,
                )
                return HttpResponseRedirect(self.get_success_url())
        except EmailAddress.DoesNotExist:
            pass

    def get_context_data(self, **kwargs):
        ret = super().get_context_data(**kwargs)
        # NOTE: For backwards compatibility
        ret["add_email_form"] = ret.get("form")
        # (end NOTE)
        return ret

    def get_ajax_data(self):
        data = []
        for emailaddress in self.self.get_object().emailaddress_set.all():
            data.append(
                {
                    "id": emailaddress.pk,
                    "email": emailaddress.email,
                    "verified": emailaddress.verified,
                    "primary": emailaddress.primary,
                }
            )
        return data


user_email_view = UserEmailView.as_view()
