import json
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from django.conf import settings
from rest_framework.exceptions import APIException


class HAPIError(APIException):
    status_code = 502
    default_detail = 'The HAPI FHIR sandbox could not be reached.'
    default_code = 'hapi_unavailable'


class HAPIFHIRClient:
    def __init__(self, base_url=None, timeout=None):
        self.base_url = (base_url or settings.HAPI_FHIR_BASE_URL).rstrip('/')
        self.timeout = timeout or settings.HAPI_FHIR_TIMEOUT

    def request(self, method, resource_type=None, resource_id=None, params=None, payload=None):
        path = ''
        if resource_type:
            path += f'/{resource_type}'
        if resource_id:
            path += f'/{resource_id}'
        url = f'{self.base_url}{path}'
        if params:
            url = f'{url}?{urlencode(params, doseq=True)}'
        body = json.dumps(payload).encode() if payload is not None else None
        request = Request(
            url,
            data=body,
            method=method,
            headers={
                'Accept': 'application/fhir+json',
                'Content-Type': 'application/fhir+json',
                'User-Agent': 'django-fhir-r4-poc/1.0',
            },
        )
        try:
            with urlopen(request, timeout=self.timeout) as response:
                response_body = response.read()
                data = json.loads(response_body) if response_body else None
                return data, response.status, dict(response.headers)
        except HTTPError as exc:
            body = exc.read()
            try:
                detail = json.loads(body) if body else {'detail': str(exc)}
            except json.JSONDecodeError:
                detail = {'detail': body.decode(errors='replace')}
            error = HAPIError(detail)
            error.status_code = exc.code
            raise error from exc
        except (URLError, TimeoutError, json.JSONDecodeError) as exc:
            raise HAPIError(str(exc)) from exc
