from crispy_forms.utils import render_crispy_form
from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core import validators
from django.forms import modelformset_factory, modelform_factory
from django.http import JsonResponse
from django.shortcuts import render, get_object_or_404
from django.template.context_processors import csrf
from django.views import View
from django_tables2 import columns, tables, SingleTableView, A
from extra_views import SearchableListMixin

from atrade_backend.common.views import (
    BaseNestedFormCreateView,
    BaseNestedFormUpdateView,
    BaseNestedFormDetailView,
)
from .models import Client, Document, DocumentType
from .forms import (
    IndividualClientForm,
    OrganizationClientForm,
    DocumentForm,
    DocumentFormHelper,
)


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


class ClientViewMixin:
    @property
    def form_class(self):
        client_type_id = self.kwargs.get("type", None)
        if client_type_id is None and self.object is not None:
            client_type_id = self.object.type

        if client_type_id is not None:
            if (
                client_type_id.lower()
                == Client.JURISTIC_TYPE_CHOICES.ORGANIZATION.lower()
            ):
                return OrganizationClientForm

        return IndividualClientForm


class ClientListView(LoginRequiredMixin, SearchableListMixin, SingleTableView):

    search_fields = [
        "user__username",
        "juristic_person_individual__identifier",
        "juristic_person_organization__registration_number",
    ]

    for person in ["juristic_person_individual", "juristic_person_organization"]:
        search_fields.append(f"{person}__contact__first_name")
        search_fields.append(f"{person}__contact__last_name")
        search_fields.append(f"{person}__contact__cell_phone")
        search_fields.append(f"{person}__contact__email_address")

    model = Client
    table_class = ClientTable


client_list_view = ClientListView.as_view()


def _remove_next_of_kin_form_if_empty(forms):
    next_of_kin_data = (
        value
        for key, value in forms["next_of_kin"].data.items()
        if key.startswith("next_of_kin")
    )

    if all(field in validators.EMPTY_VALUES for field in next_of_kin_data):
        forms.pop("next_of_kin")

    return forms


def _delete_next_of_kin_instance_if_empty(forms):
    if "next_of_kin" not in forms:
        instance = forms["client"].instance.juristic_person.contact.next_of_kin

        if instance is not None:
            instance.delete()


class ClientCreateView(LoginRequiredMixin, ClientViewMixin, BaseNestedFormCreateView):
    model = Client

    def post(self, request, *args, **kwargs):
        # Setting the object to None is the only difference between this implementation of 'post' and
        # that of ClientUpdateView.post. No easy way to reduce this duplication due to complex inheritance
        # hierarchy.
        self.object = None

        forms = self.get_forms()
        forms = _remove_next_of_kin_form_if_empty(forms)

        # Run through all of the form validations so that the
        # error dictionaries are populated
        forms_valid = all(form.is_valid() for form in forms.values())
        if not forms_valid:
            messages.error(request, self.error_message)
            return self.forms_invalid(forms)

        messages.success(request, self.success_message)
        response = self.forms_valid(forms)

        _delete_next_of_kin_instance_if_empty(forms)
        return response


client_create_view = ClientCreateView.as_view()


class ClientUpdateView(LoginRequiredMixin, ClientViewMixin, BaseNestedFormUpdateView):
    model = Client

    slug_field = "uuid"
    slug_url_kwarg = "uuid"

    def post(self, request, *args, **kwargs):
        # Setting the object is the only difference between this implementation of 'post' and
        # that of ClientCreateView.post. No easy way to reduce this duplication due to complex inheritance
        # hierarchy.
        self.object = self.get_object()

        forms = self.get_forms()
        forms = _remove_next_of_kin_form_if_empty(forms)

        # Run through all of the form validations so that the
        # error dictionaries are populated
        forms_valid = all(form.is_valid() for form in forms.values())
        if not forms_valid:
            messages.error(request, self.error_message)
            return self.forms_invalid(forms)

        messages.success(request, self.success_message)
        response = self.forms_valid(forms)

        _delete_next_of_kin_instance_if_empty(forms)
        return response


client_update_view = ClientUpdateView.as_view()


class ClientDetailView(LoginRequiredMixin, ClientViewMixin, BaseNestedFormDetailView):
    model = Client

    slug_field = "uuid"
    slug_url_kwarg = "uuid"


client_detail_view = ClientDetailView.as_view()


def make_type_limited_document_form(client, prefix=None):

    # Create Document form with document type choices limited to those of the current client's juristic person type
    class TypeLimitedDocumentForm(DocumentForm):
        def __init__(self, *args, **kwargs):
            if prefix is not None:
                kwargs.update({"prefix": prefix})

            super(TypeLimitedDocumentForm, self).__init__(*args, **kwargs)
            self.fields["type"].queryset = DocumentType.objects.filter(
                for_client_type__iexact=client.type
            )

    return TypeLimitedDocumentForm


class DocumentView(View):
    slug_field = "uuid"
    slug_url_kwarg = "uuid"

    def get(self, request, uuid):

        client = get_object_or_404(Client, uuid=uuid)
        formset = self._get_document_formset(client)
        helper = DocumentFormHelper()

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

    def post(self, request, *args, **kwargs):

        client = get_object_or_404(Client, uuid=kwargs["uuid"])

        if len(request.FILES) > 0:
            # Uploading files
            return self._upload_files(request, client)
        else:
            return self._save_changes(request, client)

    def _get_document_formset(self, client, request=None):

        document_formset = modelformset_factory(
            Document,
            form=make_type_limited_document_form(client),
            extra=1,
            can_delete=True,
        )

        if request is None:
            # Build formset containing all documents for this client
            return document_formset(
                queryset=client.juristic_person.documents.all().order_by("created")
            )
        else:
            # Build document formset from request
            return document_formset(request.POST, request.FILES)

    def _save_changes(self, request, client):

        # Saving changes to existing documents
        formset = self._get_document_formset(client, request)

        if formset.is_valid():
            saved = len(formset.forms) - formset.extra
            deleted = len(formset.deleted_forms)
            deleted_message = ""

            if deleted > 0:
                saved -= deleted if saved > 0 else 0
                deleted_message = f" Deleted {deleted} document(s)."

            formset.save()

            message = f"Saved changes to {saved} document(s).{deleted_message}"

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
                "message": f"Error saving changes",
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
            Document, form=make_type_limited_document_form(client, prefix=prefix)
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
                message = f"Replaced existing {document_type} with '{form.cleaned_data['file'].name}'"
            else:
                message = f"Uploaded {document_type} '{form.cleaned_data['file'].name}'"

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
                "message": f"Error uploading documents",
                "data": form.errors.get_json_data(),
            }
        )


document_view = DocumentView.as_view()
