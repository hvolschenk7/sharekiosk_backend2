import logging

from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status

from sharekiosk_backend.paysoft.utils import (parse_bank_verification_callback,
                                              build_verification_result_dict)
from sharekiosk_backend.paysoft.tasks import _save_verification_result
from sharekiosk_backend.clients.models import BankAccountVerification

logger = logging.getLogger(__name__)


class PaysoftCallbackAPIView(APIView):
    authentication_classes = []
    permission_classes = []

    def _process_xml_payload(self):
        xml_payload = None

        for key in ["xml_payload", "response", "payload", "xml"]:
            if key in self.request.POST:
                xml_payload = self.request.POST[key]
                break
        return xml_payload

    def post(self, request):
        try:
            returned_data = self._process_xml_payload()
            if returned_data:
                parsed_data = parse_bank_verification_callback(returned_data)
                verification_result_dict = build_verification_result_dict(parsed_data)
                ref = verification_result_dict.get("reference")
                bank_account_verification = BankAccountVerification.objects.filter(reference=ref).first()
                if bank_account_verification:
                    processed = _save_verification_result(bank_account_verification, returned_data, True)
                    if processed:
                        logger.info(f"Successfully processed bank account verification with reference {ref}")
                        return Response("OK", status=status.HTTP_200_OK)
                    else:
                        logger.error(f"Error in processing bank account verification with reference {ref}")
                        return Response("error", status=status.HTTP_400_BAD_REQUEST)
                else:
                    logger.error(f"Error in processing bank account verification "
                                 f"with reference {ref}, reference does not exist")
                    return Response("OK", status=status.HTTP_200_OK)
            else:
                logger.error(f"Error in processing xml payload {request.POST}")
                return Response({"error": f"Invalid XML passed"}, status=status.HTTP_400_BAD_REQUEST)
        except Exception as e:
            logger.error(f"Error in processing xml payload {request.POST} with error {e}")
            return Response({"error": f"Invalid XML"}, status=status.HTTP_400_BAD_REQUEST)


paysoft_callback_view_v2 = PaysoftCallbackAPIView.as_view()
