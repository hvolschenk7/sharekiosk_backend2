import requests

from django.conf import settings

from sharekiosk_backend.paysoft.utils import build_verification_payload


class PaysoftClient:

    PAYSOFT_URL = f"{settings.PAYSOFT_API_ENDPOINT}"
    PAYSOFT_API_KEY = f"{settings.PAYSOFT_API_KEY}"

    def send_verification_request(self, bank_account_details):
        verification_payload = build_verification_payload(bank_account_details)
        headers = {
            "Content-Type": "application/xml",
            "Authorization": f"Bearer {self.PAYSOFT_API_KEY}",
        }

        response = requests.post(self.PAYSOFT_URL, data=verification_payload, headers=headers)
        return response.text
