from crispy_forms.utils import render_crispy_form
from django.contrib.auth.mixins import LoginRequiredMixin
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
        fields = ["id", "user", "client_group"]
        sequence = ("id", "name", "user", "client_group", "type", "modified")
        attrs = {"class": "table text-nowrap"}

    id = columns.Column(verbose_name="Account #")

    user = columns.Column(linkify=("users:detail", [A("user")]))

    name = columns.Column(
        verbose_name="Name",
        accessor="get_full_name",
        order_by="juristic_person_individual__contact__first_name",
        linkify=("clients:detail", [A("uuid")]),
    )

    type = columns.Column(
        verbose_name="Type", accessor="get_type_display", orderable=False
    )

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
        "id",
        "user__username",
        "juristic_person_individual__contact__first_name",
        "juristic_person_individual__contact__last_name",
        "juristic_person_organization__contact__first_name",
        "juristic_person_organization__contact__last_name",
    ]
    model = Client
    table_class = ClientTable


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

            # Use the recently saved document to display a new editable version of the form immediately
            # new_form = DocumentForm(initial=vars(document))
            # helper = DocumentFormHelper()
            # helper.template = "clients/document_table_inline_form.html"
            #
            # ctx = {}
            # ctx.update(csrf(request))
            # form_html = render_crispy_form(new_form, helper=helper, context=ctx)
            #
            # return JsonResponse(
            #     {
            #         "success": True,
            #         "message": f"Uploaded document '{document}'",
            #         "data": form_html,
            #     }
            # )

        return JsonResponse(
            {
                "success": False,
                "message": f"Error uploading documents",
                "data": form.errors.get_json_data(),
            }
        )


document_view = DocumentView.as_view()
