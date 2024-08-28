import io
import hmac
import hashlib
import requests
import time
import logging


from django.conf import settings as django_settings


def map_sumsub_applicant_information_to_fields(applicant_information):
    """
    This function is used to map sumsub information to fields used in the models.
    """
    mapped_applicant_information = {
        "applicant_id": applicant_information["applicantId"],
        "inspection_id": applicant_information["inspectionId"],
        "correlation_id": applicant_information["correlationId"],
        "review_status": applicant_information["reviewStatus"],
        "createdAtMs": applicant_information["createdAtMs"],
    }
    result_info_keys = {
        "result_answer": "reviewAnswer",
        "moderation_comment": "moderationComment",
        "client_comment": "clientComment",
        "reject_labels": "rejectLabels",
        "review_reject_type": "reviewRejectType"
    }
    for key, value in result_info_keys.items():
        if value in applicant_information["reviewResult"]:
            mapped_applicant_information[key] = applicant_information["reviewResult"][value]
    return mapped_applicant_information


def map_applicant_document_information(applicant_document_information):
    """
    This method is used to map the applicant document information for processing in the sharekiosk platform.
    Parameters
    ----------
    applicant_document_information

    Returns
    -------
    Dictionary with the mapped applicant document information.
    """
    def format_document_section(section_name, section_data):
        if section_data is None:
            return None
        return {
            "required_doc_type": section_name,
            "country": section_data.get("country"),
            "id_doc_type": section_data.get("idDocType"),
            "forbidden": section_data.get("forbidden"),
            "partial_completion": section_data.get("partialCompletion"),
            "step_statuses": section_data.get("stepStatuses"),
            "review_result": {
                "result_answer": section_data.get("reviewResult", {}).get("reviewAnswer", "").lower()
            } if section_data.get("reviewResult") else None,
            "sumsub_applicant_document_type_image": [
                {
                    "image_id": image_id,
                    "review_results": {
                        "result_answer": section_data["imageReviewResults"].get(str(image_id), {}).get("reviewAnswer", "").lower()
                    } if section_data.get("imageReviewResults") else None
                } for image_id in section_data.get("imageIds", [])
            ] if section_data.get("imageIds") else []
        }

    return {
        "identity": format_document_section("IDENTITY",
                                            applicant_document_information.get("IDENTITY")),
        "proof_of_residence": format_document_section("PROOF_OF_RESIDENCE",
                                                      applicant_document_information.get("PROOF_OF_RESIDENCE")),
        "questionnaire": format_document_section("QUESTIONNAIRE",
                                                 applicant_document_information.get("QUESTIONNAIRE")),
        "selfie": format_document_section("SELFIE", applicant_document_information.get("SELFIE"))
    }


def map_applicant_document_status_to_client_status(applicant_document_status):
    """
    Maps applicant document status to the client document status present on the clients document on documentation model.
    Parameters
    ----------
    applicant_document_status

    Returns
    -------
    Mapped document application status
    """
    if applicant_document_status not in (None, ''):
        if applicant_document_status == 'green':
            return 'V'
        elif applicant_document_status == 'red':
            return 'R'
    return 'U'


def retrieve_applicant_questionnaire_image_ids(applicant_id):
    """
    Retrieves applicant questionnaire image ids from the Sumsub API Endpoint : /one for the Proof of bank account
    Parameters
    ----------
    applicant_id

    Returns
    -------
    questionnaire image ids
    """
    resp = get_applicant_questionnaire_documents(applicant_id)
    applicant_data = resp.json()
    questionnaire_image_ids = []
    if applicant_data:
        questionnaires = applicant_data.get("questionnaires", [])
        if questionnaires:
            for questionnaire in questionnaires:
                if questionnaire.get("id") == "Proof_of_bank_account":
                    questionnaire_image_id = questionnaire.get(
                        "sections", {}).get(
                        "uploadYourDocument", {}).get("items", {}).get("uploadYourProofOfBan", {}).get("value")
                    questionnaire_image_ids.append(questionnaire_image_id)
    return questionnaire_image_ids


def map_applicant_image_info_to_client_document(mapped_applicant_information):
    """
    Maps applicant images information to the document types currently existent in sharekiosk backend.
    Parameters
    ----------
    mapped_applicant_information

    Returns
    -------
    A dictionary containing the document type with the specific image ids.
    """
    def format_image_section(section_data):
        if section_data is None:
            return None
        return {
            "images_info": section_data.get(
                "sumsub_applicant_document_type_image"
            ) if section_data.get("sumsub_applicant_document_type_image") else None
        }
    return {
        "Identity document": format_image_section(mapped_applicant_information.get("identity")),
        "Proof of address": format_image_section(mapped_applicant_information.get('proof_of_residence')),
        "Bank account details": format_image_section(mapped_applicant_information.get("questionnaire"))
    }


def get_applicant_questionnaire_documents(applicant_id):
    """
    Retrieves the questionnaire documents associated with the applicant.
    Parameters
    ----------
    applicant_id

    Returns
    -------
    Response object
    """
    url = django_settings.SUMSUB_URL + '/resources/applicants/' + applicant_id + '/one'
    resp = sign_request(requests.Request('GET', url))
    s = requests.Session()
    response = s.send(resp, timeout=60)
    return response


def get_applicant_document_information(applicant_id):
    """
    Retrieves the documents and image ids associated with the applicant.
    Parameters
    ----------
    applicant_id

    Returns
    -------
    Response object
    """
    url = django_settings.SUMSUB_URL + '/resources/applicants/' + applicant_id + '/requiredIdDocsStatus'
    resp = sign_request(requests.Request('GET', url))
    s = requests.Session()
    response = s.send(resp, timeout=60)
    return response


def get_applicant_document_image(inspection_id, image_id):
    """
    Retrieves image object associated with the applicant details.
    Parameters
    ----------
    inspection_id, image_id

    Returns
    -------
    Dictionary containing information about the image, content type and filename
    """
    s = requests.Session()
    image_url = django_settings.SUMSUB_URL + '/resources/inspections/' + inspection_id + '/resources/' + str(image_id)
    document_resp = sign_request(requests.Request('GET', image_url))
    applicant_doc = s.send(document_resp, timeout=60)
    filename = ''
    content_type = applicant_doc.headers['Content-Type']
    if applicant_doc.status_code == 200:
        if applicant_doc.headers['Content-Type'] == 'image/jpeg':
            filename = str(image_id) + '.jpg'
        if applicant_doc.headers['Content-Type'] == 'image/png':
            filename = str(image_id) + '.png'
        if applicant_doc.headers['Content-Type'] == 'application/pdf':
            filename = str(image_id) + '.pdf'
    image_meta_data = {
        "filename": filename,
        "content_type": content_type,
        "image_data": applicant_doc.content
    }
    return image_meta_data


def sign_request(request: requests.Request) -> requests.PreparedRequest:
    """
    :param request: A function to sign the request for submission to sumsub
    Parameters
    ----------
    request

    Returns
    -------
    signed request.
    """
    prepared_request = request.prepare()
    now = int(time.time())
    method = request.method.upper()
    path_url = prepared_request.path_url  # includes encoded query params
    # could be None so we use an empty **byte** string here
    body = b'' if prepared_request.body is None else prepared_request.body
    if type(body) == str:
        body = body.encode('utf-8')
    data_to_sign = str(now).encode('utf-8') + method.encode('utf-8') + path_url.encode('utf-8') + body
    # hmac needs bytes
    signature = hmac.new(
        django_settings.SUMSUB_SECRET_KEY.encode('utf-8'),
        data_to_sign,
        digestmod=hashlib.sha256
    )
    prepared_request.headers['X-App-Token'] = django_settings.SUMSUB_APP_TOKEN
    prepared_request.headers['X-App-Access-Ts'] = str(now)
    prepared_request.headers['X-App-Access-Sig'] = signature.hexdigest()
    return prepared_request
