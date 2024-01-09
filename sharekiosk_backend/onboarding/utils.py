import requests, logging, json, time, uuid, hashlib, hmac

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


def get_access_token(external_user_id, level_name):
    """A function to get the access token from Sumsub """
    sumsub_base_url = settings.SUMSUB_URL or None
    params = {'userId': external_user_id, 'ttlInSecs': '600', 'levelName': level_name}
    headers = {'Content-Type': 'application/json',
               'Content-Encoding': 'utf-8'
               }
    if sumsub_base_url:
        resp = sign_request(requests.Request('POST', sumsub_base_url + '/resources/accessTokens',
                                             params=params,
                                             headers=headers))
        s = requests.Session()
        response = s.send(resp, timeout=60)
        token = (response.json()['token'])
        return token


def sign_request(request: requests.Request) -> requests.PreparedRequest:
    """A function to sign each request sent to Sumsub. Each request sent to Sumsub has to be signed. """
    # https://developers.sumsub.com/api-reference/#postman
    prepared_request = request.prepare()
    now = int(time.time())
    method = request.method.upper()
    path_url = prepared_request.path_url
    body = b'' if prepared_request.body is None else prepared_request.body
    if type(body) == str:
        body = body.encode('utf-8')
    data_to_sign = str(now).encode('utf-8') + method.encode('utf-8') + path_url.encode('utf-8') + body

    signature = hmac.new(
        settings.SUMSUB_SECRET_KEY.encode('utf-8'),
        data_to_sign,
        digestmod=hashlib.sha256
    )
    prepared_request.headers['X-App-Token'] = settings.SUMSUB_APP_TOKEN
    prepared_request.headers['X-App-Access-Ts'] = str(now)
    prepared_request.headers['X-App-Access-Sig'] = signature.hexdigest()
    return prepared_request


def get_applicant_data(applicant_id):
    """A function to retrieve applicant data from Sumsub."""
    sumsub_base_url = settings.SUMSUB_URL or None
    if sumsub_base_url:
        try:
            headers = {
                "Content-Type": "application/json",
                'Content-Encoding': 'utf-8'
            }
            resp = sign_request(requests.Request('GET', sumsub_base_url
                                                 + f"/resources/applicants/{applicant_id}/one", headers=headers
                                                 ))
            s = requests.Session()
            response = s.send(resp, timeout=60)
            response.raise_for_status()
            response = response.json()
            return response
        except requests.exceptions.HTTPError as err:
            logger.error(f"HTTP error occurred: {err}")
        except requests.exceptions.RequestException as err:
            logger.error(f"Request exception occurred: {err}")
        except Exception as err:
            logger.error(f"An unexpected error occurred: {err}")
