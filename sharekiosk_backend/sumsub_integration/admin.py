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
    list_filter = ("required_doc_type", "review_result__result_answer", "country")


@admin.register(models.SumsubApplicantDocumentTypeImage)
class SumsubApplicantDocumentTypeImageAdmin(admin.ModelAdmin):
    list_display = ("image_id", "get_sumsub_applicant_document_type_image", "review_results", "synced", "sync_error",
                    "has_sync_error", "created", "modified")
    list_filter = ("review_results__result_answer", "sumsub_applicant_document_type_image__required_doc_type", "synced",
                   "sync_error")
    search_fields = ("image_id", )

    def get_sumsub_applicant_document_type_image(self, obj):
        """
        Returns the sumsub_applicant_document_type_image
        Parameters
        ----------
        obj

        Returns
        -------

        """
        return obj.sumsub_applicant_document_type_image.required_doc_type \
            if obj.sumsub_applicant_document_type_image else None
    get_sumsub_applicant_document_type_image.short_description = "Image Document Type"


@admin.register(models.SumsubApplicantDocuments)
class SumsubApplicantDocumentsAdmin(admin.ModelAdmin):
    list_display = ("sumsub_applicant_document", "get_identity_required_doc_type",
                    "get_proof_of_residence_required_doc_type", "get_questionnaire_required_doc_type",
                    "get_selfie_required_doc_type",
                    "created", "modified")

    def get_identity_required_doc_type(self, obj):
        """
        Returns the identity_required_doc_type for the given applicant document
        Parameters
        ----------
        obj

        Returns
        -------
        """
        return obj.identity.required_doc_type if obj.identity else None
    get_identity_required_doc_type.short_description = "Identity Document Type"

    def get_proof_of_residence_required_doc_type(self, obj):
        """
        Returns the proof_of_residence_required_doc_type for the given applicant document
        Parameters
        ----------
        obj

        Returns
        -------
        """
        return obj.proof_of_residence.required_doc_type if obj.proof_of_residence else None
    get_proof_of_residence_required_doc_type.short_description = "Proof of Residence Document Type"

    def get_questionnaire_required_doc_type(self, obj):
        """
        Returns the questionnaire_required_doc_type for the given applicant document
        Parameters
        ----------
        obj

        Returns
        -------
        """
        return obj.questionnaire.required_doc_type if obj.questionnaire else None
    get_questionnaire_required_doc_type.short_description = "Questionnaire Document Type"

    def get_selfie_required_doc_type(self, obj):
        """
        Returns the selfie_required_doc_type for the given applicant document
        Parameters
        ----------
        obj

        Returns
        -------
        """
        return obj.selfie.required_doc_type if obj.selfie else None
    get_selfie_required_doc_type.short_description = "Selfie Document Type"
