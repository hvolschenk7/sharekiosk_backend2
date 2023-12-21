import requests, logging, json

from django.conf import settings
from .models import Onboarding

logger = logging.getLogger('onboarding_tasks')


def create_client(client_data, applicant):
    """This is a function to create a client via the client create endpoint."""
    try:
        onboarding = Onboarding.objects.get(applicant_id=applicant)
    except Exception as e:
        raise e
    base_url = settings.STATIC_URL_PREFIX or None
    if base_url:
        try:
            headers = {'Content-Type': 'application/json'}
            response = requests.post(
                f"{base_url}/clients/api/v2/client/create/",
                data=json.dumps(client_data),
                headers=headers
            )
            if response.status_code == 200:
                response_ = response.json()
                if response_['success']:
                    onboarding.client_created = True
                    onboarding.client_created_error = ''
                    onboarding.save()
                else:
                    logger.error(response_['data'])
                    onboarding.client_created = False
                    onboarding.client_created_error = response_['data']
                    onboarding.save()
                return response_
            else:
                logger.error(response)
                onboarding.client_created = False
                onboarding.client_created_error = response
                onboarding.save()
                raise Exception(response)
        except Exception as e:
            logger.error(e)
            onboarding.client_created = False
            onboarding.client_created_error = e
            onboarding.save()
            raise e
    else:
        raise Exception(f"URL does not exist")
