import xml.etree.ElementTree as ET

from django.conf import settings


def build_verification_payload(bank_verification_details: dict) -> str:
    """
    Build the XML payload for the verification request.

    Args:
        bank_verification_details ()

    Returns:
        str: XML payload string.
    """
    root = ET.Element("APIRealTimeVerificationRequest")
    headers = ET.SubElement(root, "Headers")
    records = ET.SubElement(root, "Records")
    totals = ET.SubElement(root, "Totals")
    file_contents = ET.SubElement(records, "FileContents")

    ET.SubElement(headers, "PsVer").text = "2.0.1"
    ET.SubElement(headers, "Client").text = f"{settings.PAYSOFT_CLIENT_CODE}"
    ET.SubElement(headers, "Reference").text = bank_verification_details.get("reference")
    ET.SubElement(headers, "UniqueId").text = bank_verification_details.get("reference")
    ET.SubElement(headers, "CallBackUrl").text = f"{settings.PAYSOFT_CALLBACK_URL}"

    ET.SubElement(file_contents, "FirstNames").text = bank_verification_details.get("firstnames")
    ET.SubElement(file_contents, "Surname").text = bank_verification_details.get("surname")
    ET.SubElement(file_contents, "AccountNumber").text = bank_verification_details.get("account_number")
    ET.SubElement(file_contents, "BranchCode").text = bank_verification_details.get("branch_code")
    ET.SubElement(file_contents, "Reference").text = bank_verification_details.get("reference")
    ET.SubElement(file_contents, "Email").text = bank_verification_details.get("email_address")
    ET.SubElement(file_contents, "Telephone").text = bank_verification_details.get("telephone")
    ET.SubElement(file_contents, "AccountType").text = bank_verification_details.get("account_type") or 1

    ET.SubElement(totals, "Records").text = 1
    ET.SubElement(totals, "BranchHash").text = bank_verification_details.get("branch_code")
    ET.SubElement(totals, "AccountHash").text = bank_verification_details.get("account_number")

    xml_payload = ET.tostring(root, encoding="utf-8", method="xml").decode("utf-8")
    return xml_payload
