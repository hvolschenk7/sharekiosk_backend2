import xml.etree.ElementTree as ET

from django.conf import settings
from django.contrib.sites.models import Site
from django.urls import reverse


def get_callback_url():
    base_url = f"{settings.PAYSOFT_CALL_BACK_BASE_URL}"
    path = reverse("paysoft:paysoft_callback_api_v2")

    return "https://63d582336057.ngrok-free.app" + f"{path}"

    # return f"{base_url}{path}"


def build_verification_payload(bank_verification_details: dict) -> str:
    """
    Build the XML payload for the verification request.

    Args:
        bank_verification_details ()

    Returns:
        str: XML payload string.
    """
    root = ET.Element("APIRealTimeVerificationRequest")
    headers = ET.SubElement(root, "Header")
    records = ET.SubElement(root, "Records")
    totals = ET.SubElement(root, "Totals")
    file_contents = ET.SubElement(records, "FileContents")

    ET.SubElement(headers, "PsVer").text = "2.0.1"
    ET.SubElement(headers, "Client").text = f"{settings.PAYSOFT_CLIENT_CODE}"
    ET.SubElement(headers, "Reference").text = bank_verification_details.get("reference")
    ET.SubElement(headers, "UniqueId").text = bank_verification_details.get("reference")
    ET.SubElement(headers, "CallBackUrl").text = get_callback_url()

    ET.SubElement(file_contents, "Name").text = bank_verification_details.get("account_holder")
    ET.SubElement(file_contents, "IdNumber").text = bank_verification_details.get("id_number")
    ET.SubElement(file_contents, "AccountNumber").text = bank_verification_details.get("account_number")
    ET.SubElement(file_contents, "BranchCode").text = bank_verification_details.get("branch_code")
    ET.SubElement(file_contents, "Reference").text = bank_verification_details.get("reference")
    ET.SubElement(file_contents, "Email").text = bank_verification_details.get("email_address")
    ET.SubElement(file_contents, "Telephone").text = bank_verification_details.get("telephone")
    ET.SubElement(file_contents, "AccountType").text = bank_verification_details.get("account_type", str(0))

    ET.SubElement(totals, "Records").text = str(1)
    ET.SubElement(totals, "BranchHash").text = bank_verification_details.get("branch_code")
    ET.SubElement(totals, "AccountHash").text = bank_verification_details.get("account_number")

    xml_payload = ET.tostring(root, encoding="utf-8", method="xml").decode("utf-8")

    return xml_payload


def get_value(node, tag):
    if node is None:
        return None
    child = node.find(tag)
    return child.text if child is not None else None


def find_first(root, tags):
    for tag in tags:
        element = root.find(tag)
        if element is not None:
            return element
    return None


def parse_bank_verification(xml_string):
    root = ET.fromstring(xml_string)

    top = {
        "result_code": get_value(root, "Result"),
        "batch_code": get_value(root, "BatchCode"),
        "total_fee": get_value(root, "TotalFeeExcludingVAT"),
        "unique_id": get_value(root, "UniqueId"),
        "result_message": get_value(root, "ResultMessage"),
    }

    banv_node = root.find("BanvRealtimeResult")
    banv_data = None

    if banv_node is not None:
        banv_data = {
            "account_number": get_value(banv_node, "AccountNumber"),
            "account_type": get_value(banv_node, "AccountType"),
            "email": get_value(banv_node, "Email"),
            "flags": get_value(banv_node, "Flags"),
            "id_number": get_value(banv_node, "IDNumber"),
            "initials": get_value(banv_node, "Initials"),
            "name": get_value(banv_node, "Name"),
            "reference": get_value(banv_node, "Reference"),
            "realtime_result_text": get_value(banv_node, "Result"),
            "telephone": get_value(banv_node, "Telephone"),
        }

    cdv_results_node = root.find("CDVResults")
    cdv_data = None

    if cdv_results_node is not None:
        result_nodes = cdv_results_node.findall("Result")
        for res_node in result_nodes:
            cdv_data = {
                "account_number": get_value(res_node, "AccountNumber"),
                "branch_code": get_value(res_node, "BranchCode"),
                "customer_code": get_value(res_node, "CustomerCode"),
                "reference": get_value(res_node, "Reference"),
                "result": get_value(res_node, "Result"),
            }

    return {
        "top": top,
        "banv_realtime_result": banv_data,
        "cdv_results": cdv_data,
    }


def parse_bank_verification_callback(xml_string):
    root = ET.fromstring(xml_string)

    top = {
        "result_code": get_value(root, "Result"),
        "batch_code": get_value(root, "BatchCode"),
        "total_fee": get_value(root, "TotalFeeExcludingVAT"),
        "unique_id": get_value(root, "UniqueId"),
        "result_message": get_value(root, "ResultMessage"),
    }

    banv_nodes = root.find("BanvResults")
    banv_data = None

    if banv_nodes is not None:
        banv_nodes_ = banv_nodes.findall("Result")
        for banv_node in banv_nodes_:
            banv_data = {
                "account_number": get_value(banv_node, "AccountNumber"),
                "account_type": get_value(banv_node, "AccountType"),
                "email": get_value(banv_node, "Email"),
                "flags": get_value(banv_node, "Flags"),
                "id_number": get_value(banv_node, "IDNumber"),
                "initials": get_value(banv_node, "Initials"),
                "name": get_value(banv_node, "Name"),
                "reference": get_value(banv_node, "Reference"),
                "realtime_result_text": get_value(banv_node, "Result"),
                "telephone": get_value(banv_node, "Telephone"),
            }
    cdv_results_node = root.find("CDVResults")
    cdv_data = None

    if cdv_results_node is not None:
        result_nodes = cdv_results_node.findall("Result")
        for res_node in result_nodes:
            cdv_data = {
                "account_number": get_value(res_node, "AccountNumber"),
                "branch_code": get_value(res_node, "BranchCode"),
                "customer_code": get_value(res_node, "CustomerCode"),
                "reference": get_value(res_node, "Reference"),
                "result": get_value(res_node, "Result"),
            }

    return {
        "top": top,
        "banv_realtime_result": banv_data,
        "cdv_results": cdv_data,
    }


def build_verification_result_dict(verification_result):
    verification_result_dict = {
        "result_code": verification_result.get("top", {}).get("result_code", None),
        "batch_code": verification_result.get("top", {}).get("batch_code", None),
        "unique_id": verification_result.get("top", {}).get("unique_id", None),
        "total_fee_ex_vat": verification_result.get("top", {}).get("total_fee", None)
    }
    banv = verification_result.get("banv_realtime_result")
    if banv:
        verification_result_dict.update ({
            "result_message": verification_result.get("top", {}).get("result_message", None),
            "account_number": verification_result.get("banv_realtime_result", {}).get("account_number", None),
            "account_type": verification_result.get("banv_realtime_result", {}).get("account_type", None),
            "email": verification_result.get("banv_realtime_result", {}).get("email", None),
            "flags": verification_result.get("banv_realtime_result", {}).get("flags", None),
            "id_number": verification_result.get("banv_realtime_result", {}).get("id_number", None),
            "initials": verification_result.get("banv_realtime_result", {}).get("initials", None),
            "name": verification_result.get("banv_realtime_result", {}).get("name", None),
            "reference": verification_result.get("banv_realtime_result", {}).get("reference", None),
            "realtime_result_text": verification_result.get(
                "banv_realtime_result", {}).get("realtime_result_text", None),
            "telephone": verification_result.get("banv_realtime_result", {}).get("telephone", None),
        })
    cdv_results_ = verification_result.get("cdv_results")
    if cdv_results_:
        verification_result_dict.update({
            "cdv_result_account_number": verification_result.get("cdv_results", {}).get("account_number", None),
            "cdv_result_branch_code": verification_result.get("cdv_results", {}).get("branch_code", None),
            "cdv_result_customer_code": verification_result.get("cdv_results", {}).get("customer_code", None),
            "cdv_result_reference": verification_result.get("cdv_results", {}).get("reference", None),
            "cdv_result_result": verification_result.get("cdv_results", {}).get("result", None)
        })
    return verification_result_dict
