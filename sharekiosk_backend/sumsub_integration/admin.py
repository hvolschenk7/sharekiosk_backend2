from django.contrib import admin

from . import models


@admin.register(models.SumsubApplicantInformation)
class SumsubApplicantInformationAdmin(admin.ModelAdmin):
    list_display = ("client", "applicant_id", "review_status", "synced",
                    "has_sync_error", "sync_error", "created", "modified")
    list_filter = ("review_status", "synced", "has_sync_error", "created", "modified")
    search_fields = ("client__user__username", "applicant_id")


@admin.register(models.SumsubApplicantDocumentType)
class SumsubApplicantDocumentTypeAdmin(admin.ModelAdmin):
    list_display = ("required_doc_type", "country", "id_doc_type", "forbidden", "partial_completion", "step_statuses",
                    "review_result", "created", "modified")
    list_filter = ("required_doc_type", "review_result", "country")


@admin.register(models.SumsubApplicantDocumentTypeImage)
class SumsubApplicantDocumentTypeImageAdmin(admin.ModelAdmin):
    list_display = ("image_id", "sumsub_applicant_document_type_image", "review_results", "synced", "sync_error",
                    "has_sync_error", "created", "modified")
    list_filter = ("review_results", "synced", "sync_error")
    search_fields = ("image_id", "sumsub_applicant_document_type_image")


@admin.register(models.SumsubApplicantDocuments)
class SumsubApplicantDocumentsAdmin(admin.ModelAdmin):
    list_display = ("sumsub_applicant_document", "identity", "proof_of_residence", "questionnaire", "selfie",
                    "created", "modified")
