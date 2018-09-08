from crispy_forms.utils import render_crispy_form
from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin, PermissionRequiredMixin
from django.core import validators
from django.forms import modelformset_factory, modelform_factory
from django.http import JsonResponse
from django.shortcuts import render, get_object_or_404
from django.template.context_processors import csrf
from django.utils.text import slugify
from django.views import View
from django.views.generic import UpdateView, CreateView, DetailView
from django_tables2 import columns, tables, SingleTableView, A
from extra_views import SearchableListMixin
from django.utils.translation import ugettext_lazy as _

from ..common.views import NestedFormView
from .models import Client, Document, Individual, Company, JuristicPersonMixin, Trust
from .forms import (
    IndividualClientForm,
    CompanyClientForm,
    DocumentForm,
    DocumentFormHelper,
    TrustClientForm,
)


def _remove_alternate_contact_form_if_empty(forms):
    """ Remove alternate contact form from post request if it is empty. """

    alternate_contact_data = (
        value
        for key, value in forms["alternate_contact"].data.items()
        if key.startswith("alternate_contact")
    )

    if all(field in validators.EMPTY_VALUES for field in alternate_contact_data):
        forms.pop("alternate_contact")

    return forms


def _delete_alternate_contact_instance_if_empty(forms):
    """ Delete alternate contact instance if an empty form was posted. """

    if "alternate_contact" not in forms:
        instance = forms["client"].instance.juristic_person.contact.alternate_contact

        if instance is not None:
            instance.delete()


def _get_client_type_options():
    configured_client_types = JuristicPersonMixin.get_configured_person_types()

    client_type_options = {}

    for client_type in configured_client_types:
        client_type = (
            client_type.replace("juristic_person_", "").replace("_", " ").capitalize()
        )
        client_type_options[slugify(client_type)] = client_type

    return client_type_options


class ClientTable(tables.Table):
    class Meta:
        model = Client
        fields = ["user"]
        sequence = ("name", "identifier", "phone", "email", "user", "modified")
        attrs = {"class": "table text-nowrap"}

    name = columns.Column(
        verbose_name="Name",
        accessor="get_full_name",
        order_by="juristic_person_individual__contact__first_name",
        linkify=("clients:detail", [A("uuid")]),
    )

    identifier = columns.Column(
        verbose_name="ID", accessor="juristic_person.identifier"
    )

    phone = columns.Column(
        verbose_name="Cell", accessor="juristic_person.contact.cell_phone"
    )

    email = columns.Column(
        verbose_name="Email", accessor="juristic_person.contact.email_address"
    )

    user = columns.Column(linkify=("users:detail", [A("user")]))

    modified = columns.DateColumn(format="D, N j, Y, G:i")


class ClientListView(LoginRequiredMixin, PermissionRequiredMixin, SearchableListMixin, SingleTableView):

    permission_required = "clients.view_client"

    search_fields = [
        "user__username",
        "juristic_person_individual__identifier",
        "juristic_person_company__registration_number",
        "juristic_person_trust__trust_number",
    ]

    for person in JuristicPersonMixin.get_configured_person_types():
        search_fields.append(f"{person}__contact__first_name")
        search_fields.append(f"{person}__contact__last_name")
        search_fields.append(f"{person}__contact__cell_phone")
        search_fields.append(f"{person}__contact__email_address")

    model = Client
    table_class = ClientTable

    def get_context_data(self, **kwargs):
        kwargs["client_types"] = _get_client_type_options()
        return super().get_context_data(**kwargs)


client_list_view = ClientListView.as_view()


class ClientView(LoginRequiredMixin, PermissionRequiredMixin, NestedFormView):

    permission_required = "clients.view_client"

    form_mappings = {
        slugify(Individual._meta.verbose_name.title()): IndividualClientForm,
        slugify(Company._meta.verbose_name.title()): CompanyClientForm,
        slugify(Trust._meta.verbose_name.title()): TrustClientForm,
    }

    @property
    def client_type(self):
        client_type = self.kwargs.get("type", None)
        if client_type is None and self.object is not None:
            client_type = slugify(self.object.type)

        return client_type

    @property
    def form_class(self):
        return self.form_mappings[self.client_type]

    def get_context_data(self, **kwargs):
        kwargs["client_type_display"] = _get_client_type_options()[self.client_type]
        kwargs["client_type"] = self.client_type
        return super().get_context_data(**kwargs)

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()

        data = kwargs.get("data", {})

        # Copy residential address to postal address, if required.
        if (
            self.request.method in ("POST", "PUT")
            and data.get("postal-checkbox", "") == "on"
        ):
            new_data = data.copy()

            for key, value in data.items():
                if key.startswith("residential_address"):
                    new_data[key.replace("residential", "postal")] = value

            kwargs["data"] = new_data

        return kwargs

    def post(self, request, *args, **kwargs):

        forms = self.get_forms()
        forms = _remove_alternate_contact_form_if_empty(forms)

        # Run through all of the form validations so that the
        # error dictionaries are populated
        forms_valid = all(form.is_valid() for form in forms.values())
        if not forms_valid:
            messages.error(request, self.error_message)
            return self.forms_invalid(forms)

        messages.success(request, self.success_message)
        response = self.forms_valid(forms)

        _delete_alternate_contact_instance_if_empty(forms)
        return response


class ClientCreateView(ClientView, CreateView):

    permission_required = "clients.add_client"
    model = Client

    @property
    def success_message(self):
        return f"{self.model._meta.verbose_name.capitalize()} created!"

    @property
    def error_message(self):
        return f"Error creating new {self.model._meta.verbose_name.capitalize()} - please review validation errors for details."

    def post(self, request, *args, **kwargs):
        self.object = None

        return super().post(request, *args, **kwargs)


client_create_view = ClientCreateView.as_view()


class ClientUpdateView(ClientView, UpdateView):

    permission_required = "clients.change_client"
    model = Client

    slug_field = "uuid"
    slug_url_kwarg = "uuid"

    def get(self, request, *args, **kwargs):

        self.object = self.get_object()

        kwargs["has_identical_addresses"] = (
            self.object.juristic_person.residential_address
            == self.object.juristic_person.postal_address
        )

        context = self.get_context_data(**kwargs)
        return self.render_to_response(context)

    def post(self, request, *args, **kwargs):
        self.object = self.get_object()

        return super().post(request, *args, **kwargs)


client_update_view = ClientUpdateView.as_view()


class ClientDetailView(ClientView, DetailView):
    model = Client

    slug_field = "uuid"
    slug_url_kwarg = "uuid"

    def get_forms(self, read_only=True):
        # Get forms in read-only mode.
        return super().get_forms(read_only=read_only)

    def get(self, request, *args, **kwargs):

        self.object = self.get_object()

        kwargs["has_identical_addresses"] = (
            self.object.juristic_person.residential_address
            == self.object.juristic_person.postal_address
        )

        context = self.get_context_data(**kwargs)
        return self.render_to_response(context)


client_detail_view = ClientDetailView.as_view()


class DocumentView(LoginRequiredMixin, PermissionRequiredMixin, View):

    permission_required = "clients.view_document"
    slug_field = "uuid"
    slug_url_kwarg = "uuid"

    @classmethod
    def _get_document_formset(cls, client, request=None, read_only=False):

        extra = 1 if read_only else 0

        document_formset = modelformset_factory(
            Document,
            form=DocumentForm.type_limited_document_form_factory(client.type),
            extra=extra,
            can_delete=not read_only,
        )

        if request is None:
            # Build formset containing all documents for this client
            return document_formset(
                queryset=client.juristic_person.documents.all().order_by("created")
            )
        else:
            # Build document formset from request
            return document_formset(request.POST, request.FILES)

    def get(self, request, uuid, **kwargs):

        client = get_object_or_404(Client, uuid=uuid)

        read_only=kwargs.pop("read_only", False)
        formset = self._get_document_formset(client, read_only=read_only)
        helper = DocumentFormHelper(read_only=read_only)

        return render(
            self.request,
            "clients/document_upload.html",
            {
                "object": client,
                "formset": formset,
                "helper": helper,
                "form_id": "document-list",
            },
        )


class DocumentDetailView(DocumentView):
    def get(self, request, uuid, **kwargs):
        # Always retrieve form in read only mode
        kwargs["read_only"] = True
        return super().get(request, uuid, **kwargs)


document_detail_view = DocumentDetailView.as_view()


class DocumentUpdateView(DocumentView):

    permission_required = "clients.change_document"

    def get(self, request, uuid, **kwargs):
        # Always retrieve form in editable mode
        kwargs["read_only"] = False
        return super().get(request, uuid, **kwargs)

    def post(self, request, *args, **kwargs):

        client = get_object_or_404(Client, uuid=kwargs["uuid"])

        if len(request.FILES) > 0:
            # Uploading files
            return self._upload_files(request, client)
        else:
            return self._save_changes(request, client)

    def _save_changes(self, request, client):

        # Saving changes to existing documents
        formset = self._get_document_formset(client, request)

        if formset.is_valid():
            saved = len(formset.forms) - formset.extra
            deleted = len(formset.deleted_forms)
            deleted_message = ""

            if deleted > 0:
                saved -= deleted if saved > 0 else 0
                deleted_message = _(f" Deleted {deleted} document(s).")

            formset.save()

            message = _(f"Saved changes to {saved} document(s).{deleted_message}")

            # Use the recently saved document to display a new editable version of the form immediately
            formset = self._get_document_formset(client)
            helper = DocumentFormHelper()
            context = {"object": client, "form_id": "document-list"}
            context.update(csrf(request))

            formset_html = render_crispy_form(formset, helper=helper, context=context)

            return JsonResponse(
                {"success": True, "message": message, "data": formset_html}
            )

        formset_errors = {}

        for form in formset:
            if form.errors:
                formset_errors.update(form.errors.get_json_data())

        return JsonResponse(
            {
                "success": False,
                "message": _(f"Error saving changes"),
                "data": formset_errors,
            }
        )

    def _upload_files(self, request, client):

        if next(request.FILES.items())[0].startswith("dropzone"):
            # Uploading files from drop zone
            prefix = "dropzone"
        else:
            prefix = next(request.FILES.items())[0]
            prefix = prefix[: prefix.index("-file")]

        document_form = modelform_factory(
            Document,
            form=DocumentForm.type_limited_document_form_factory(
                client.type, prefix=prefix
            ),
        )

        document_id = request.POST.get(f"{prefix}-uuidmodel_ptr", "")

        if document_id:
            # Replacing file for an existing document
            document = get_object_or_404(Document, id=document_id)
            form = document_form(request.POST, request.FILES, instance=document)
        else:
            # Uploading file for new document.
            # Set juristic person to that of current client to ensure form is valid when constructed
            document = Document(juristic_person=client.juristic_person)
            form = document_form(request.POST, request.FILES, instance=document)

        if form.is_valid():
            document_type = form.cleaned_data["type"]
            document_type = document_type.type if document_type else "file"

            if document_id:
                message = _(
                    f"Replaced existing {document_type} with '{form.cleaned_data['file'].name}'"
                )
            else:
                message = _(
                    f"Uploaded {document_type} '{form.cleaned_data['file'].name}'"
                )

            form.save()

            formset = self._get_document_formset(client)
            helper = DocumentFormHelper()
            context = {"object": client, "form_id": "document-list"}
            context.update(csrf(request))

            formset_html = render_crispy_form(formset, helper=helper, context=context)

            return JsonResponse(
                {"success": True, "message": message, "data": formset_html}
            )

        return JsonResponse(
            {
                "success": False,
                "message": _(f"Error uploading documents"),
                "data": form.errors.get_json_data(),
            }
        )


document_update_view = DocumentUpdateView.as_view()
