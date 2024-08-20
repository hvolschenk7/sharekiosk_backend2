import json
from django.utils import timezone
from django.db import models

from model_utils.models import TimeStampedModel

from ..core.fields import AuditedModelFieldTracker
from ..core.models import AuditedModel


from django.utils.translation import ugettext_lazy as _

from model_utils import Choices

from sharekiosk_backend.clients.models import Client


class SumsubApplicantInformation(AuditedModel):

    client = models.ForeignKey(
        Client,
        related_name="client_sumsub_applicant_information",
        on_delete=models.PROTECT,
        help_text=_("The client information retrieved from sumsub."),
    )
    applicant_id = models.CharField(
        _("Applicant ID"),
        max_length=255,
        help_text=_("The applicant ID as retrieved from sumsub."),
    )
    inspection_id = models.CharField(
        _("Inspection ID"),
        max_length=255,
        help_text=_("The inspection ID as retrieved from sumsub."),
        null=True,
        blank=True
    )
    correlation_id = models.CharField(
        _("Correlation ID"),
        max_length=255,
        help_text=_("The correlation ID as retrieved from sumsub."),
        null=True,
        blank=True
    )
    review_status = models.CharField(
        _("Review status"),
        max_length=255,
        help_text=_("The review status as retrieved from sumsub."),
        null=True,
        blank=True
    )
    createdAtMs = models.DateTimeField(
        null=True,
        blank=True,
        help_text=_("The createdAtMs field as retrieved from sumsub."),
    )
    synced = models.BooleanField(
        _("Synced"),
        default=False,
        help_text=_("This is a field to check if the record is synced with sumsub."),
    )
    sync_error = models.CharField(
        _("Sync Error"),
        max_length=255,
        null=True,
        blank=True,
        help_text=_("This is a field to check the error raised on sync with sumsub."),
    )
    has_sync_error = models.BooleanField(
        _("Has Sync Error"),
        default=False,
        help_text=_("This is a field a field to record the sync with sumsub."),
    )

    change_tracker = AuditedModelFieldTracker()

    class Meta:
        verbose_name = _("sumsub applicant information")
        verbose_name_plural = _("sumsub applicants information")
        unique_together = ["client", "applicant_id"]

    def __str__(self):
        return self.applicant_id or None

    @property
    def client_sumsub_status(self):
        instance = self.sumsub_applicant_information_set.first()
        return instance.result_answer if instance.answer else None


class SumsubApplicantResultInformationMixin(TimeStampedModel):

    RESULT_CHOICES = Choices(
        ("red", _("RED")),
        ("green", _("GREEN"))
    )

    result_answer = models.CharField(
        _("Result Answer"),
        choices=RESULT_CHOICES,
        max_length=20,
        null=True,
        blank=True,
        help_text=_("The result answer associated with this sumsub applicant entry."),
    )
    moderation_comment = models.TextField(
        _("Moderation Comment"),
        null=True,
        blank=True,
        help_text=_("The moderation comment as retrieved from sumsub."),
    )
    client_comment = models.TextField(
        _("Client Comment"),
        null=True,
        blank=True,
        help_text=_("The client comment as retrieved from sumsub."),
    )
    reject_labels = models.TextField(
        _("Reject Labels"),
        null=True,
        blank=True,
        help_text=_("The reject labels as retrieved from sumsub."),
    )
    review_reject_type = models.CharField(
        _("Result Review Reject Type"),
        max_length=255,
        null=True,
        blank=True,
        help_text=_("The review reject type as retrieved from sumsub."),
    )

    change_tracker = AuditedModelFieldTracker()

    class Meta:
        abstract = True

    def __str__(self):
        return self.result_answer

    def set_reject_labels(self, labels):
        self.reject_labels = json.dumps(labels)

    def get_reject_labels(self):
        if self.reject_labels:
            return json.loads(self.reject_labels)
        return []


class SumsubApplicantResultInformation(SumsubApplicantResultInformationMixin):

    sumsub_applicant_information = models.ForeignKey(
        SumsubApplicantInformation,
        on_delete=models.DO_NOTHING,
        related_name="sumsub_applicant_information",
        help_text=_("The sumsub applicant result information.")
    )

    class Meta:
        verbose_name = _("Sumsub Applicant Result Information")
        verbose_name_plural = _("Sumsub Applicant Results Information")


class SumsubApplicantDocumentReviewResult(SumsubApplicantResultInformationMixin):
    class Meta:
        verbose_name = _("Sumsub Applicant Document Review Result")
        verbose_name_plural = _("Sumsub Applicant Documents Review Result")


class SumsubApplicantDocumentTypeImageReviewResult(SumsubApplicantResultInformationMixin):

    class Meta:
        verbose_name = _("sumsub applicant document image review result")
        verbose_name_plural = _("sumsub applicant document image review results")


class SumsubApplicantDocumentType(AuditedModel):

    DOCUMENT_TYPES = (
        ('IDENTITY', 'Identity'),
        ('PROOF_OF_RESIDENCE', 'Proof of Residence'),
        ('QUESTIONNAIRE', 'Questionnaire'),
        ('SELFIE', 'Selfie'),
    )

    required_doc_type = models.CharField(
        max_length=50,
        choices=DOCUMENT_TYPES,
        help_text=_("The required document type for the sumsub applicant workflow."),
    )
    country = models.CharField(
        max_length=3,
        null=True,
        blank=True,
        help_text=_("The country of the sumsub applicant document as received from sumsub."),
    )
    id_doc_type = models.CharField(
        max_length=50,
        null=True,
        blank=True,
        help_text=_("The id of the sumsub applicant document as received from sumsub."),
    )
    forbidden = models.BooleanField(
        null=True,
        blank=True,
        help_text=_("The forbidden status of the sumsub applicant document type as received from sumsub."),
    )
    partial_completion = models.BooleanField(
        null=True,
        blank=True,
        help_text=_("The partial completion status of the sumsub applicant document as received from sumsub."),
    )
    step_statuses = models.CharField(
        max_length=255,
        null=True,
        blank=True,
        help_text=_("The step statuses of the sumsub applicant document as received from sumsub."),
    )
    review_result = models.ForeignKey(
        SumsubApplicantDocumentReviewResult,
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        help_text=_("The review result associated with this sumsub applicant document type."),
    )

    change_tracker = AuditedModelFieldTracker()

    class Meta:
        verbose_name = _("sumsub applicant document type")
        verbose_name_plural = _("sumsub applicant documents types")


class SumsubApplicantDocumentTypeImage(TimeStampedModel):
    image_id = models.CharField(
        max_length=50,
        unique=True,
        help_text=_("The image id of the sumsub applicant document type as received from sumsub."),
    )
    sumsub_applicant_document_type_image = models.ForeignKey(
        SumsubApplicantDocumentType,
        related_name="sumsub_applicant_document_type_image",
        on_delete=models.DO_NOTHING,
        help_text=_("The sumsub applicant document type for this image."),
    )
    review_results = models.ForeignKey(
        SumsubApplicantDocumentTypeImageReviewResult,
        related_name="sumsub_applicant_document_type_image_review_results",
        null=True,
        blank=True,
        on_delete=models.DO_NOTHING,
        help_text=_("The review results for this image as received from sumsub."),
    )
    synced = models.BooleanField(
        _("Synced"),
        default=False,
        help_text=_("This is a field to check if the record is synced with Sumsub.")
    )
    sync_error = models.CharField(
        _("Sync Error"),
        max_length=255,
        null=True,
        blank=True,
        help_text=_("This is a field to check the error raised on sync with Sumsub.")
    )
    has_sync_error = models.BooleanField(
        _("Has Sync Error"),
        default=False,
        help_text=_("This is a field a field to record the sync with Sumsub.")
    )

    class Meta:
        verbose_name = _("sumsub applicant document type image")
        verbose_name_plural = _("sumsub applicant document type images")


class SumsubApplicantDocuments(AuditedModel):

    sumsub_applicant_document = models.ForeignKey(
        SumsubApplicantInformation,
        related_name="client_sumsub_applicant_document",
        on_delete=models.PROTECT,
        help_text=_("The client applicant document information retrieved from sumsub.")
    )
    identity = models.ForeignKey(
        SumsubApplicantDocumentType,
        related_name="identity_section",
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        help_text=_("The identity section of the sumsub applicant document."),
    )
    proof_of_residence = models.ForeignKey(
        SumsubApplicantDocumentType,
        related_name="proof_of_residence_section",
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        help_text=_("The proof of residence section of the sumsub applicant document."),
    )
    questionnaire = models.ForeignKey(
        SumsubApplicantDocumentType,
        related_name="questionnaire_section",
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        help_text=_("The questionnaire section of the sumsub applicant document."),
    )
    selfie = models.ForeignKey(
        SumsubApplicantDocumentType,
        related_name="selfie_section",
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        help_text=_("The selfie section of the sumsub applicant document."),
    )

    change_tracker = AuditedModelFieldTracker()

    class Meta:
        verbose_name = _("sumsub applicant documents")
        verbose_name_plural = _("sumsub applicants documents")
