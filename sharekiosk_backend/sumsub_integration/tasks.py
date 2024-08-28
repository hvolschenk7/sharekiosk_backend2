import dramatiq
import logging

from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils import timezone
from rest_framework import serializers

from sharekiosk_backend.clients.api.serializers.core import ClientDocumentSerializerV2
from sharekiosk_backend.clients.models import Client, Individual, Document, DocumentType

from sharekiosk_backend.sumsub_integration.api.serializers import (
    SumsubApplicantInformationUpdateSerializer,
    SumsubApplicantResultInformationSerializer,
    SumsubApplicantDocumentsSerializer
)
from .models import (SumsubApplicantInformation,
                     SumsubApplicantResultInformation,
                     SumsubApplicantDocumentTypeImage,
                     SumsubApplicantDocuments)
from .utils import (map_applicant_document_information, get_applicant_document_information,
                    retrieve_applicant_questionnaire_image_ids,
                    map_applicant_image_info_to_client_document,
                    get_applicant_document_image,
                    map_applicant_document_status_to_client_status
                    )

logger = logging.getLogger('sumsub_integration')


def append_applicant_questionnaire_images(applicant_id, mapped_applicant_information):
    """
    Appends applicant questionnaire information specifically images info to the applicant information as their data
    is stored on a different endpoint on sumsub.
    Parameters
    ----------
    applicant_id
    mapped_applicant_information

    Returns
    -------
    mapped applicant information
    """
    applicant_questionnaire_data = retrieve_applicant_questionnaire_image_ids(applicant_id)
    applicant_questionnaire_results = mapped_applicant_information.get(
        "questionnaire", {}).get("review_result", {}).get("result_answer", None)
    questionnaire_image_results = {}
    if applicant_questionnaire_data:
        for questionnaire_data in applicant_questionnaire_data:
            image_results = {"image_id": questionnaire_data,
                             "review_results": {"result_answer": applicant_questionnaire_results}}
            questionnaire_image_results.update(image_results)
    if (
        mapped_applicant_information.get("questionnaire") is not None and
        mapped_applicant_information["questionnaire"].get("sumsub_applicant_document_type_image") is not None and
        questionnaire_image_results
    ):
        mapped_applicant_information["questionnaire"]["sumsub_applicant_document_type_image"].append(
            questionnaire_image_results
        )

    return mapped_applicant_information


def get_mapped_applicant_information_required_docs(applicant_id):
    """
    This function returns a mapped applicant information with the appended documents information from two sumsub
    endpoints: /one and /requiredDocs
    Parameters
    ----------
    applicant_id

    Returns
    -------
    mapped applicant information
    """
    mapped_application_information = {}
    sumsub_applicant_info = SumsubApplicantInformation.objects.get(applicant_id=applicant_id)
    received_application_information = get_applicant_document_information(applicant_id)
    if received_application_information:
        mapped_application_information = map_applicant_document_information(
            received_application_information.json())
        mapped_application_information["sumsub_applicant_document"] = sumsub_applicant_info.id
        mapped_application_information = append_applicant_questionnaire_images(
            applicant_id, mapped_application_information
        )
    return mapped_application_information


def post_save_applicant_result_details_update(applicant_id):
    """
    Updates the final applicant result details from Sumsub
    Parameters
    ----------
    applicant_id

    Returns
    -------
    None
    """
    mapped_application_information = get_mapped_applicant_information_required_docs(applicant_id)
    if mapped_application_information:
        sumsub_applicant_document = mapped_application_information["sumsub_applicant_document"]
        if SumsubApplicantDocuments.objects.filter(sumsub_applicant_document=sumsub_applicant_document).exists():
            sumsub_applicant_document_instance = SumsubApplicantDocuments.objects.get(
                sumsub_applicant_document=sumsub_applicant_document)
            SumsubApplicantDocumentsSerializer().update(sumsub_applicant_document_instance, mapped_application_information)
        else:
            docs_serializer = SumsubApplicantDocumentsSerializer(data=mapped_application_information)
            if docs_serializer.is_valid():
                docs_serializer.save()
            else:
                raise serializers.ValidationError(docs_serializer.errors)

@dramatiq.actor
def post_save_process_applicant_result_images(applicant_id):
    """
    This is a method to save the processed result images from Sumsub.
    Parameters
    ----------
    applicant_id

    Returns
    -------
    None
    """
    # Retrieve necessary data
    mapped_application_information = get_mapped_applicant_information_required_docs(applicant_id)
    applicant_documents = map_applicant_image_info_to_client_document(mapped_application_information)
    sumsub_applicant_info = SumsubApplicantInformation.objects.get(applicant_id=applicant_id)
    client = sumsub_applicant_info.client

    # Prepare the client document details
    client_document = prepare_client_document(client)

    # Process each applicant document
    for applicant_document, images_data in applicant_documents.items():
        if not images_data or "images_info" not in images_data:
            continue

        process_images(applicant_document, images_data["images_info"], sumsub_applicant_info, client_document)


def prepare_client_document(client):
    """
    Prepare the initial client document dictionary based on the client's juristic person type.
    """
    if client.juristic_person_individual:
        return {'juristic_person_individual': client.juristic_person_individual.identifier}
    elif client.juristic_person_trust:
        return {'juristic_person_trust': client.juristic_person_trust.trust_number}
    elif client.juristic_person_company:
        return {'juristic_person_company': client.juristic_person_company.registration_number}
    return {}


def process_images(applicant_document, images_info, sumsub_applicant_info, client_document):
    """
    Process each image and save the corresponding client document.
    """
    for image in images_info:
        image_data = fetch_image_data(sumsub_applicant_info.inspection_id, image)
        file = create_uploaded_file(image_data)
        image_id = image.get("image_id")
        try:
            image_instance = SumsubApplicantDocumentTypeImage.objects.get(image_id=image_id)
        except SumsubApplicantDocumentTypeImage.DoesNotExist:
            raise Exception(f"Image with image id {image_id} "
                            f"does not exist for application id {sumsub_applicant_info.applicant_id}")
        if file:
            client_document.update({
                "type": applicant_document,
                "file": file,
                "status": map_applicant_document_status_to_client_status(
                    image.get("review_results", {}).get("result_answer", '')
                )
            })
            serializer = ClientDocumentSerializerV2(data=client_document)
            if serializer.is_valid():
                serializer.save()
                image_instance.synced = True
                image_instance.sync_error = ''
                image_instance.has_sync_error = False
                image_instance.save()
            else:
                image_instance.synced = False
                image_instance.has_sync_error = True
                image_instance.sync_error = serializer.errors
                image_instance.save()
        else:
            image_instance.synced = False
            image_instance.has_sync_error = True
            image_instance.sync_error = (f"Invalid filename, content_type, or image data for image with id"
                                         f" {image.get('image_id')}")
            image_instance.save()
            logger.error(f"Invalid filename, content_type, or image data for image with id {image.get('image_id')}")


def fetch_image_data(inspection_id, image):
    """
    Fetch image data given an inspection ID and an image dictionary.
    """
    return get_applicant_document_image(inspection_id, image.get("image_id", None))


def create_uploaded_file(image_data):
    """
    Create a SimpleUploadedFile from image data if it is valid.
    """
    file_name = image_data.get("filename", None)
    content_type = image_data.get("content_type", None)
    image_data = image_data.pop("image_data", None)

    if image_data and file_name and content_type:
        return SimpleUploadedFile(name=file_name, content=image_data, content_type=content_type)
    return None


def save_client_document(client_document):
    """
    Serialize and save the client document, raising an error if the data is invalid.
    """
    serializer = ClientDocumentSerializerV2(data=client_document)
    if serializer.is_valid():
        serializer.save()
    else:
        raise serializers.ValidationError(serializer.errors)


@dramatiq.actor
def post_save_client_update(sumsub_applicant_information_id, new_data):
    """
    Updates the client record associated with this sumsub applicant result.
    Returns
    -------

    """
    sumsub_applicant_info = SumsubApplicantInformation.objects.get(id=sumsub_applicant_information_id)
    try:
        if new_data["result_answer"] == SumsubApplicantResultInformation.RESULT_CHOICES.red:
            Client.objects.filter(id=sumsub_applicant_info.client.id).update(
                sumsub_status=Client.SUMSUB_STATUS_CHOICES.rejected)
            if sumsub_applicant_info.client.is_individual:  # Update the FICA flag for individual clients to False.
                Individual.objects.filter(id=sumsub_applicant_info.client.juristic_person.id).update(
                    fica_compliant=False
                )
            if 'review_reject_type' in new_data and new_data["review_reject_type"] == 'FINAL':
                post_save_applicant_result_details_update(sumsub_applicant_info.applicant_id)
                post_save_process_applicant_result_images.send(sumsub_applicant_info.applicant_id)

        if new_data["result_answer"] == SumsubApplicantResultInformation.RESULT_CHOICES.green:
            if sumsub_applicant_info.client.is_individual:  # Update the FICA flag for individual clients to True.
                Individual.objects.filter(id=sumsub_applicant_info.client.juristic_person.id).update(
                    fica_compliant=True
                )
            Client.objects.filter(id=sumsub_applicant_info.client.id).update(
                sumsub_status=Client.SUMSUB_STATUS_CHOICES.verified, sumsub_verified_date=timezone.now(),
                registry_sync_active=True, registry_sync_time=timezone.now()
            )
            post_save_applicant_result_details_update(sumsub_applicant_info.applicant_id)
            post_save_process_applicant_result_images.send(sumsub_applicant_info.applicant_id)
    except Exception as e:
        raise e


@dramatiq.actor
def create_sumsub_applicant_result_information(sumsub_applicant_information_id, new_data):
    """
    Create a new record for a sumsub applicant result information
    Parameters
    ----------
    new_data
    sumsub_applicant_information_id

    Returns
    -------

    """
    new_data["sumsub_applicant_information"] = sumsub_applicant_information_id
    new_data["result_answer"] = new_data["result_answer"].lower()  # Make it to lower case to match expected field value
    result_serializer = SumsubApplicantResultInformationSerializer(data=new_data)
    if result_serializer.is_valid():
        result_serializer.save()
        post_save_client_update.send(sumsub_applicant_information_id, new_data)
    else:
        logger.error(
            f"Error trying to create sumsub applicant result information with error {result_serializer.errors}"
        )


@dramatiq.actor
def update_applicant_information(applicant_id, new_data):
    """
    Update a sumsub applicant information as received from the Webhook.
    Parameters
    ----------
    applicant_id
    new_data

    Returns
    -------

    """
    try:
        applicant_info = SumsubApplicantInformation.objects.get(applicant_id=applicant_id)
        serializer = SumsubApplicantInformationUpdateSerializer(applicant_info, data=new_data, partial=True)

        if serializer.is_valid():
            serializer.save()
            applicant_info.synced = True
            applicant_info.has_sync_error = False
            applicant_info.sync_error = ''
            applicant_info.save()
            create_sumsub_applicant_result_information.send(applicant_info.id, new_data)
        else:
            applicant_info.synced = False
            applicant_info.has_sync_error = True
            applicant_info.sync_error = serializer.errors
            applicant_info.save()
    except SumsubApplicantInformation.DoesNotExist:
        logger.error(f"Applicant ID with id {applicant_id} does not exist")
