from collections import OrderedDict

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import ImproperlyConfigured
from django.http import HttpResponseRedirect
from django.views.generic import CreateView, DetailView, UpdateView, ListView
from django.views.generic.edit import ModelFormMixin
from django_tables2 import columns, tables, SingleTableView, A
from extra_views import SearchableListMixin

from .models import Client
from . import forms


class MultiFormView(ModelFormMixin):
    """ View containing one ore more nested forms. """

    # A dictionary of tuples used to find related objects relative to the root instance and
    # create a nested form for each.
    #
    # NOTE: the last form in the dictionary needs to correspond with the root object being edited.
    #
    # Format:
    #   form_prefix: (form_class, attribute string)
    form_classes = OrderedDict({})

    def __init__(self):
        if not self.form_classes:
            raise ImproperlyConfigured("No form classes specified for multi form view")

        if self.form_classes and self.root_form.Meta.model != self.model:
            raise ImproperlyConfigured(
                "Last class in form_classes should correspond with view model"
            )

    @property
    def root_form(self):
        return next(reversed(self.form_classes.values()))[0]

    @property
    def success_message(self):
        return f"{self.root_form.Meta.model._meta.verbose_name.capitalize()} saved!"

    @property
    def error_message(self):
        return f"Error saving {self.root_form.Meta.model._meta.verbose_name.capitalize()} - please review validation errors for details."

    def get_forms(self, read_only=False):
        form_kwargs = self.get_form_kwargs()
        return forms.get_forms(self.form_classes, read_only=read_only, **form_kwargs)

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

        forms = self.get_forms()

        has_errors = False
        for form in forms.values():
            # Run through all of the form validations so that the
            # error dictionaries are populated
            has_errors = not form.is_valid() or has_errors

        if has_errors:
            messages.error(request, self.error_message)
            return self.forms_invalid(forms)

        messages.success(request, self.success_message)
        return self.forms_valid(forms)

    def forms_invalid(self, forms):
        """If the forms are invalid, render the invalid forms."""
        return self.render_to_response(self.get_context_data(forms=forms))

    def forms_valid(self, forms):
        """If the form is valid, save the associated model."""
        for form in forms.values():
            form.save()

        return HttpResponseRedirect(self.get_success_url())


class BaseMultiFormCreateView(CreateView, MultiFormView):
    @property
    def success_message(self):
        return f"{self.root_form.Meta.model._meta.verbose_name.capitalize()} created!"

    @property
    def error_message(self):
        return f"Error creating new {self.root_form.Meta.model._meta.verbose_name.capitalize()} - please review validation errors for details."

    def post(self, request, *args, **kwargs):

        self.object = None
        return super(BaseMultiFormCreateView, self).post(request, *args, **kwargs)

    def forms_valid(self, forms):
        # No easy way to determine order in which objects should be created and how
        # to set foreign key relationships. Each sub class to provide own implementation.
        raise NotImplemented(
            "No 'forms_valid' method implemented for creating new model objects"
        )


class BaseMultiFormUpdateView(UpdateView, MultiFormView):
    def post(self, request, *args, **kwargs):

        self.object = self.get_object()
        return super(BaseMultiFormUpdateView, self).post(request, *args, **kwargs)


class BaseMultiFormDetailView(MultiFormView, DetailView):
    def get_forms(self, read_only=True):
        # Get forms in read-only mode.
        return super(BaseMultiFormDetailView, self).get_forms(read_only=True)


class ClientViewMixin:
    # TODO: rest_framework.utils.model_meta.get_field_info(instance) might provide a
    # programmatic solution to deriving all related models and forms
    form_classes = OrderedDict(
        {
            "next_of_kin": (
                forms.NextOfKinForm,
                "juristic_person_individual.contact.next_of_kin",
            ),
            "contact": (forms.ContactForm, "juristic_person_individual.contact"),
            "bank_account": (
                forms.BankAccountForm,
                "juristic_person_individual.bank_account",
            ),
            "address": (forms.AddressForm, "juristic_person_individual.address"),
            "juristic_person_individual": (
                forms.IndividualForm,
                "juristic_person_individual",
            ),
            "user": (forms.UserForm, "user"),
            "client": (forms.ClientForm, ""),
        }
    )


class ClientTable(tables.Table):
    class Meta:
        model = Client
        fields = ["id", "user", "client_group"]
        sequence = ("id", "name", "user", "client_group", "type", "modified")

    id = columns.Column(
        verbose_name="Account #",
    )

    name = columns.Column(
        verbose_name="Name",
        accessor="get_full_name",
        order_by="juristic_person_individual__contact__first_name",
        linkify=("clients:detail", [A('uuid')])
    )

    type = columns.Column(
        verbose_name="Type",
        accessor="type",
        orderable=False,
    )

    modified = columns.DateColumn(
        short=False
        # format="d/m/y"
    )


class ClientListView(LoginRequiredMixin, SearchableListMixin, SingleTableView):
    search_fields = [
        "id",
        "user__username",
        "juristic_person_individual__contact__first_name",
        "juristic_person_individual__contact__last_name",
        "juristic_person_organization__contact__first_name",
        "juristic_person_organization__contact__last_name",
    ]
    model = Client
    table_class=ClientTable

    # def get_queryset(self):
    #     self.queryset = Client.objects.all().values("id", "uuid", "user")
    #     return super(ClientListView, self).get_queryset()

    def get_table_data(self):
        data = super(ClientListView, self).get_table_data()
        return data


client_list_view = ClientListView.as_view()


class ClientCreateView(LoginRequiredMixin, ClientViewMixin, BaseMultiFormCreateView):
    model = Client
    form_class = forms.ClientForm

    @classmethod
    def create_client(cls, forms):
        bank_account = forms["bank_account"].save()
        address = forms["address"].save()

        contact = forms["contact"].save()
        next_of_kin_form = forms["next_of_kin"]
        next_of_kin_form.instance.for_contact = contact
        next_of_kin_form.save()

        individual_form = forms["juristic_person_individual"]

        individual_form.instance.bank_account = bank_account
        individual_form.instance.address = address
        individual_form.instance.contact = contact
        individual = individual_form.save()

        user = forms["user"].save()

        client_form = forms["client"]
        client_form.instance.user = user
        client_form.instance.juristic_person_individual = individual
        client_form.clean()

        return client_form.save()

    def forms_valid(self, forms):
        """If the form is valid, save the associated models."""

        self.object = self.create_client(forms)

        return HttpResponseRedirect(self.get_success_url())


client_create_view = ClientCreateView.as_view()


class ClientUpdateView(LoginRequiredMixin, ClientViewMixin, BaseMultiFormUpdateView):
    model = Client
    form_class = forms.ClientForm

    slug_field = "uuid"
    slug_url_kwarg = "uuid"


client_update_view = ClientUpdateView.as_view()


class ClientDetailView(LoginRequiredMixin, ClientViewMixin, BaseMultiFormDetailView):
    model = Client
    form_class = forms.ClientForm

    slug_field = "uuid"
    slug_url_kwarg = "uuid"


client_detail_view = ClientDetailView.as_view()
