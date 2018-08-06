from collections import OrderedDict

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.http import HttpResponseRedirect
from django.views.generic import CreateView, DetailView, UpdateView
from django.views.generic.edit import ModelFormMixin
from django_tables2 import columns, tables, SingleTableView, A
from extra_views import SearchableListMixin

from .utils import rgetattr
from .models import Client
from .forms import IndividualClientForm, OrganizationClientForm


class NestedFormView(ModelFormMixin):
    """ View containing one or more nested forms. """

    @property
    def success_message(self):
        return f"{self.model._meta.verbose_name.capitalize()} saved!"

    @property
    def error_message(self):
        return f"Error saving {self.model._meta.verbose_name.capitalize()} - please review validation errors for details."

    def get_forms(self, read_only=False):
        """
           Starting at the parent form instance, try to instantiate each nested form recursively.
        """
        form_kwargs = self.get_form_kwargs()
        form_kwargs["read_only"] = read_only
        forms = OrderedDict({})

        def get_nested_forms(form, form_kwargs):
            # Get nested forms
            parent_instance = form_kwargs["instance"]
            for nested_form_class in form.Meta.nested_forms:
                nested_instance = parent_instance

                if parent_instance is not None:
                    nested_instance = rgetattr(
                        parent_instance, nested_form_class.Meta.foreign_key_field
                    )

                    try:
                        if nested_instance is not None:
                            # Check to ensure that the nested instance is itself a model instance
                            getattr(nested_instance, "pk")
                        elif read_only:
                            # Don't need to show empty forms in display mode
                            continue
                    except AttributeError:
                        # No attributes: must be a queryset - get object
                        # TODO: validate assumption that there will always be a 1:1 relationship
                        # between "instance" and "nested_instance"?
                        nested_instance = nested_instance.get()

                form_kwargs["parent_instance"] = parent_instance
                form_kwargs["instance"] = nested_instance
                nested_form = nested_form_class(**form_kwargs)

                forms[nested_form.Meta.foreign_key_field] = nested_form
                if getattr(nested_form.Meta, "nested_forms", None):
                    get_nested_forms(nested_form, form_kwargs)

        # Get parent form
        form = self.form_class(**form_kwargs)
        forms[self.model.__name__.lower()] = form

        get_nested_forms(form, form_kwargs)
        return forms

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

        # Run through all of the form validations so that the
        # error dictionaries are populated
        forms_valid = all(form.is_valid() for form in forms.values())
        if not forms_valid:
            messages.error(request, self.error_message)
            return self.forms_invalid(forms)

        messages.success(request, self.success_message)
        return self.forms_valid(forms)

    def form_invalid(self, form):
        raise NotImplemented("Please use 'forms_invalid' instead for MultiFormViews")

    def forms_invalid(self, forms):
        """If the forms are invalid, render the invalid forms."""
        return self.render_to_response(self.get_context_data(forms=forms))

    def form_valid(self, form):
        raise NotImplemented("Please use 'forms_valid' instead for MultiFormViews")

    def forms_valid(self, forms):
        """If the forms are valid, save the associated models."""

        foreign_instances = {}

        def update_foreignkey_fields(form):
            for foreign_class, foreign_key_relationships in foreign_instances.items():
                if isinstance(form.instance, foreign_class):

                    for attr, instance in foreign_key_relationships.items():
                        setattr(form.instance, attr, instance)

        def store_foreign_instances(form):
            if hasattr(form.Meta, "parent_model"):
                foreign_key_relationships = foreign_instances.get(
                    form.Meta.parent_model, {}
                )
                foreign_key_relationships[form.Meta.foreign_key_field] = self.object

                foreign_instances[form.Meta.parent_model] = foreign_key_relationships

        # Create instances in reverse order, resolving foreign fields as necessary
        for form in reversed(forms.values()):

            update_foreignkey_fields(form)

            self.object = form.save()

            store_foreign_instances(form)

        return HttpResponseRedirect(self.get_success_url())


class BaseNestedFormCreateView(NestedFormView, CreateView):
    @property
    def success_message(self):
        return f"{self.model._meta.verbose_name.capitalize()} created!"

    @property
    def error_message(self):
        return f"Error creating new {self.model._meta.verbose_name.capitalize()} - please review validation errors for details."

    def post(self, request, *args, **kwargs):

        self.object = None
        return super(BaseNestedFormCreateView, self).post(request, *args, **kwargs)


class BaseNestedFormUpdateView(NestedFormView, UpdateView):
    def post(self, request, *args, **kwargs):

        self.object = self.get_object()
        return super(BaseNestedFormUpdateView, self).post(request, *args, **kwargs)


class BaseNestedFormDetailView(NestedFormView, DetailView):
    def get_forms(self, read_only=True):
        # Get forms in read-only mode.
        return super(BaseNestedFormDetailView, self).get_forms(read_only=True)


class ClientTable(tables.Table):
    class Meta:
        model = Client
        fields = ["id", "user", "client_group"]
        sequence = ("id", "name", "user", "client_group", "type", "modified")

    id = columns.Column(verbose_name="Account #")

    name = columns.Column(
        verbose_name="Name",
        accessor="get_full_name",
        order_by="juristic_person_individual__contact__first_name",
        linkify=("clients:detail", [A("uuid")]),
    )

    type = columns.Column(verbose_name="Type", accessor="type", orderable=False)

    modified = columns.DateColumn(short=False)


class ClientViewMixin:
    @property
    def form_class(self):
        client_type = self.kwargs.get("type", None)
        if client_type is None and self.object is not None:
            client_type = self.object.type

        if client_type is not None:
            if client_type.lower() == "organization":
                return OrganizationClientForm

        return IndividualClientForm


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
    table_class = ClientTable

    # def get_queryset(self):
    #     self.queryset = Client.objects.all().values("id", "uuid", "juristic_person_individual_id", "juristic_person_organization_id", "client_group", "user", "modified")
    #     return super(ClientListView, self).get_queryset()

    def get_table_data(self):
        data = super(ClientListView, self).get_table_data()
        return data


client_list_view = ClientListView.as_view()


class ClientCreateView(LoginRequiredMixin, ClientViewMixin, BaseNestedFormCreateView):
    model = Client


client_create_view = ClientCreateView.as_view()


class ClientUpdateView(LoginRequiredMixin, ClientViewMixin, BaseNestedFormUpdateView):
    model = Client

    slug_field = "uuid"
    slug_url_kwarg = "uuid"


client_update_view = ClientUpdateView.as_view()


class ClientDetailView(LoginRequiredMixin, ClientViewMixin, BaseNestedFormDetailView):
    model = Client

    slug_field = "uuid"
    slug_url_kwarg = "uuid"


client_detail_view = ClientDetailView.as_view()
