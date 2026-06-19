from rest_framework.response import Response
from rest_framework.views import exception_handler


def operation_outcome(message, severity='error', code='processing', diagnostics=None):
    issue = {
        'severity': severity,
        'code': code,
        'details': {'text': message},
    }
    if diagnostics:
        issue['diagnostics'] = diagnostics
    return {'resourceType': 'OperationOutcome', 'issue': [issue]}


def fhir_exception_handler(exc, context):
    response = exception_handler(exc, context)
    if response is None:
        return None

    detail = response.data
    if isinstance(detail, dict):
        message = '; '.join(
            f'{key}: {", ".join(map(str, value)) if isinstance(value, list) else value}'
            for key, value in detail.items()
        )
    else:
        message = str(detail)

    response.data = operation_outcome(
        message,
        code='not-found' if response.status_code == 404 else 'invalid',
    )
    response.content_type = 'application/fhir+json'
    return response
