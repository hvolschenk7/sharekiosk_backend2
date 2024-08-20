from django.shortcuts import get_object_or_404

from rest_framework import serializers

from sharekiosk_backend.clients.models import Client
from sharekiosk_backend.clients.api.serializers.core import ClientSerializerV2
from sharekiosk_backend.sumsub_integration.models import (
    SumsubApplicantInformation,
    SumsubApplicantResultInformation,
    SumsubApplicantDocumentReviewResult,
    SumsubApplicantDocumentTypeImageReviewResult,
    SumsubApplicantDocumentType,
    SumsubApplicantDocumentTypeImage,
    SumsubApplicantDocuments
)


class SumsubApplicantInformationCreateSerializer(serializers.ModelSerializer):
    uuid = serializers.UUIDField(write_only=True)
    client = ClientSerializerV2(read_only=True)

    class Meta:
        model = SumsubApplicantInformation
        fields = ["applicant_id", "uuid", "inspection_id", "correlation_id", "review_status",
                  "createdAtMs", "synced", "sync_error", "has_sync_error", "client"]
        read_only_fields = ["client"]

    def create(self, validated_data):
        uuid = validated_data.pop("uuid")
        client = get_object_or_404(Client, uuid=uuid)
        sumsub_applicant = SumsubApplicantInformation.objects.create(client=client, **validated_data)
        return sumsub_applicant


class SumsubApplicantResultInformationSerializer(serializers.ModelSerializer):
    reject_labels = serializers.JSONField(required=False, allow_null=True)

    class Meta:
        model = SumsubApplicantResultInformation
        fields = ["sumsub_applicant_information", "result_answer", "moderation_comment", "client_comment",
                  "reject_labels", "review_reject_type"]


class SumsubApplicantInformationUpdateSerializer(serializers.ModelSerializer):

    class Meta:
        model = SumsubApplicantInformation
        fields = ["applicant_id", "inspection_id", "correlation_id", "review_status",
                  "createdAtMs", "synced", "sync_error", "has_sync_error"]


class SumsubApplicantDocumentReviewResultSerializer(serializers.ModelSerializer):
    reject_labels = serializers.JSONField(required=False, allow_null=True)

    class Meta:
        model = SumsubApplicantDocumentReviewResult
        fields = '__all__'


class SumsubApplicantDocumentTypeImageReviewResultSerializer(serializers.ModelSerializer):
    reject_labels = serializers.JSONField(required=False, allow_null=True)

    class Meta:
        model = SumsubApplicantDocumentTypeImageReviewResult
        fields = '__all__'


class SumsubApplicantDocumentTypeImageSerializer(serializers.ModelSerializer):
    review_results = SumsubApplicantDocumentTypeImageReviewResultSerializer(required=False, allow_null=True)

    class Meta:
        model = SumsubApplicantDocumentTypeImage
        fields = ['image_id', 'review_results']

    def create(self, validated_data):
        review_results_data = validated_data.pop('review_results', None)
        review_results = None
        if review_results_data:
            reject_labels = review_results_data.pop('reject_labels', None)
            review_results = SumsubApplicantDocumentTypeImageReviewResult.objects.create(**review_results_data)
            if reject_labels:
                if isinstance(review_results.reject_labels, str):
                    review_results.set_reject_labels(reject_labels)
                else:
                    review_results.reject_labels = reject_labels
                review_results.save()
        image_instance = SumsubApplicantDocumentTypeImage.objects.create(
            review_results=review_results, **validated_data)
        return image_instance

    def update(self, instance, validated_data):
        review_results_data = validated_data.pop('review_results', None)
        if review_results_data:
            review_results_instance = instance.review_results
            if review_results_instance:
                # Update the existing review results instance
                reject_labels = review_results_data.pop('reject_labels', None)
                for attr, value in review_results_data.items():
                    setattr(review_results_instance, attr, value)
                if reject_labels is not None:
                    review_results_instance.reject_labels = reject_labels
                review_results_instance.save()
            else:
                # Create a new review results instance
                reject_labels = review_results_data.pop('reject_labels', None)
                review_results_instance = SumsubApplicantDocumentTypeImageReviewResult.objects.create(
                    **review_results_data
                )
                if reject_labels:
                    review_results_instance.reject_labels = reject_labels
                    review_results_instance.save()
                instance.review_results = review_results_instance

        # Update the image instance fields
        for attr, value in validated_data.items():
            setattr(instance, attr, value)

        instance.save()
        return instance


class SumsubApplicantDocumentTypeSerializer(serializers.ModelSerializer):
    review_result = SumsubApplicantDocumentReviewResultSerializer(required=False, allow_null=True)
    sumsub_applicant_document_type_image = SumsubApplicantDocumentTypeImageSerializer(many=True)

    class Meta:
        model = SumsubApplicantDocumentType
        fields = [
            'required_doc_type', 'country', 'id_doc_type', 'forbidden',
            'partial_completion', 'step_statuses', 'review_result',
            'sumsub_applicant_document_type_image'
        ]

    def create(self, validated_data):
        review_result_data = validated_data.pop('review_result', None)
        review_result = None
        if review_result_data:
            reject_labels = review_result_data.pop('reject_labels', None)
            review_result = SumsubApplicantDocumentReviewResult.objects.create(**review_result_data)
            if reject_labels:
                if isinstance(review_result.reject_labels, str):
                    review_result.set_reject_labels(reject_labels)
                else:
                    review_result.reject_labels = reject_labels
                review_result.save()

        images_data = validated_data.pop('sumsub_applicant_document_type_image', [])
        document_type_instance = SumsubApplicantDocumentType.objects.create(review_result=review_result,
                                                                            **validated_data)

        for image_data in images_data:
            review_results_data = image_data.pop('review_results', None)
            review_results_instance = None
            if review_results_data:
                review_results_instance = SumsubApplicantDocumentTypeImageReviewResult.objects.create(
                    **review_results_data)

            image_id = image_data.get('image_id')
            if SumsubApplicantDocumentTypeImage.objects.filter(image_id=image_id).exists():
                continue  # Skip this image since it already exists
            else:
                SumsubApplicantDocumentTypeImage.objects.create(
                    sumsub_applicant_document_type_image=document_type_instance,
                    review_results=review_results_instance,
                    **image_data
                )

        return document_type_instance

    def update(self, instance, validated_data):
        # Handle the update for the review_result
        review_result_data = validated_data.pop('review_result', None)
        if review_result_data:
            if instance.review_result:
                SumsubApplicantDocumentReviewResultSerializer().update(instance.review_result, review_result_data)
            else:
                instance.review_result = SumsubApplicantDocumentReviewResultSerializer.create(
                    SumsubApplicantDocumentReviewResultSerializer(), validated_data=review_result_data)

        images_data = validated_data.pop('sumsub_applicant_document_type_image', [])
        for image_data in images_data:
            image_id = image_data.get('image_id')
            image_instance = SumsubApplicantDocumentTypeImage.objects.filter(image_id=image_id).first()
            if image_instance:
                SumsubApplicantDocumentTypeImageSerializer().update(image_instance, image_data)
            else:
                SumsubApplicantDocumentTypeImageSerializer.create(
                    SumsubApplicantDocumentTypeImageSerializer(), validated_data=image_data)

        for attr, value in validated_data.items():
            setattr(instance, attr, value)

        instance.save()
        return instance


class SumsubApplicantDocumentsSerializer(serializers.ModelSerializer):
    identity = SumsubApplicantDocumentTypeSerializer(required=False, allow_null=True)
    proof_of_residence = SumsubApplicantDocumentTypeSerializer(required=False, allow_null=True)
    questionnaire = SumsubApplicantDocumentTypeSerializer(required=False, allow_null=True)
    selfie = SumsubApplicantDocumentTypeSerializer(required=False, allow_null=True)

    class Meta:
        model = SumsubApplicantDocuments
        fields = [
            'sumsub_applicant_document', 'identity',
            'proof_of_residence', 'questionnaire', 'selfie'
        ]

    def create(self, validated_data):
        # Check for existing document sections first
        identity_data = validated_data.pop('identity', None)
        proof_of_residence_data = validated_data.pop('proof_of_residence', None)
        questionnaire_data = validated_data.pop('questionnaire', None)
        selfie_data = validated_data.pop('selfie', None)

        identity_instance = None
        if identity_data:
            identity_instance = self._handle_document_type_creation_or_update(instance=None, data=identity_data)

        proof_of_residence_instance = None
        if proof_of_residence_data:
            proof_of_residence_instance = self._handle_document_type_creation_or_update(
                instance=None, data=proof_of_residence_data
            )

        questionnaire_instance = None
        if questionnaire_data:
            questionnaire_instance = self._handle_document_type_creation_or_update(
                instance=None, data=questionnaire_data
            )

        selfie_instance = None
        if selfie_data:
            selfie_instance = self._handle_document_type_creation_or_update(instance=None, data=selfie_data)

        sumsub_applicant_document_instance = SumsubApplicantDocuments.objects.create(
            sumsub_applicant_document=validated_data.get('sumsub_applicant_document'),
            identity=identity_instance,
            proof_of_residence=proof_of_residence_instance,
            questionnaire=questionnaire_instance,
            selfie=selfie_instance
        )

        return sumsub_applicant_document_instance

    def update(self, instance, validated_data):
        identity_data = validated_data.pop('identity', None)
        if identity_data:
            instance.identity = self._handle_document_type_creation_or_update(
                instance=instance.identity, data=identity_data
            )

        proof_of_residence_data = validated_data.pop('proof_of_residence', None)
        if proof_of_residence_data:
            instance.proof_of_residence = self._handle_document_type_creation_or_update(
                instance=instance.proof_of_residence, data=proof_of_residence_data
            )

        questionnaire_data = validated_data.pop('questionnaire', None)
        if questionnaire_data:
            instance.questionnaire = self._handle_document_type_creation_or_update(
                instance=instance.questionnaire, data=questionnaire_data
            )

        selfie_data = validated_data.pop('selfie', None)
        if selfie_data:
            instance.selfie = self._handle_document_type_creation_or_update(instance=instance.selfie, data=selfie_data)

        instance.save()
        return instance

    @staticmethod
    def _handle_document_type_creation_or_update(instance, data):
        if instance:
            return SumsubApplicantDocumentTypeSerializer().update(instance, data)
        else:
            return SumsubApplicantDocumentTypeSerializer().create(data)
