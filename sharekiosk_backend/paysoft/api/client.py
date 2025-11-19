import requests

from django.conf import settings

from sharekiosk_backend.paysoft.utils import build_verification_payload


class PaysoftClient:

    PAYSOFT_URL = f"{settings.PAYSOFT_API_ENDPOINT}"
    PAYSOFT_API_KEY = f"{settings.PAYSOFT_API_KEY}"

    def send_verification_request(self, bank_account_details):
        verification_payload = build_verification_payload(bank_account_details)
        verification_url = f"{self.PAYSOFT_URL}/RealtimeVerification"

        payload = {
            "key": self.PAYSOFT_API_KEY,
            "request": verification_payload
        }
        headers = {
            "Content-Type": "application/x-www-form-urlencoded",
        }

        response = requests.post(verification_url, data=payload, headers=headers)
        print(response.text)
        return response
