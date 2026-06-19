from copy import deepcopy
from datetime import date

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from .models import FHIRResource
from .validators import validate_resource


def _first_coding_code(concept):
    if not isinstance(concept, dict):
        return ''
    for coding in concept.get('coding', []):
        if isinstance(coding, dict) and coding.get('code'):
            return str(coding['code'])
    return ''


def _reference(resource, field='subject'):
    value = resource.get(field, {})
    return value.get('reference', '') if isinstance(value, dict) else ''


def _patient_name(resource):
    names = resource.get('name', [])
    name = names[0] if names and isinstance(names[0], dict) else {}
    given = name.get('given', [])
    return str(name.get('family', '')), str(given[0]) if given else ''


def extracted_fields(resource):
    resource_type = resource['resourceType']
    family_name, given_name = _patient_name(resource) if resource_type == 'Patient' else ('', '')
    birth_date = None
    if resource_type == 'Patient' and resource.get('birthDate'):
        birth_date = date.fromisoformat(resource['birthDate'])

    code = ''
    if resource_type == 'Observation':
        code = _first_coding_code(resource.get('code'))
    elif resource_type == 'MedicationRequest':
        code = _first_coding_code(resource.get('medicationCodeableConcept'))

    return {
        'patient_reference': _reference(resource),
        'status': str(resource.get('status', '')),
        'code': code,
        'family_name': family_name,
        'given_name': given_name,
        'gender': str(resource.get('gender', '')),
        'birth_date': birth_date,
    }


def canonical_resource(resource, resource_id, version):
    result = deepcopy(resource)
    result['id'] = resource_id
    meta = deepcopy(result.get('meta', {}))
    meta['versionId'] = str(version)
    meta['lastUpdated'] = timezone.now().isoformat().replace('+00:00', 'Z')
    result['meta'] = meta
    return result


@transaction.atomic
def create_resource(resource_type, payload):
    validate_resource(payload, resource_type)
    resource_id = FHIRResource.new_id()
    resource = canonical_resource(payload, resource_id, 1)
    return FHIRResource.objects.create(
        id=resource_id,
        resource_type=resource_type,
        resource=resource,
        version=1,
        **extracted_fields(resource),
    )


@transaction.atomic
def update_resource(instance, payload):
    validate_resource(payload, instance.resource_type, instance.id)
    instance.version += 1
    instance.resource = canonical_resource(payload, instance.id, instance.version)
    for key, value in extracted_fields(instance.resource).items():
        setattr(instance, key, value)
    instance.save()
    return instance


def search_bundle(request, resource_type, queryset):
    resources = [item.resource for item in queryset]
    self_url = request.build_absolute_uri()
    return {
        'resourceType': 'Bundle',
        'type': 'searchset',
        'timestamp': timezone.now().isoformat().replace('+00:00', 'Z'),
        'total': len(resources),
        'link': [{'relation': 'self', 'url': self_url}],
        'entry': [
            {
                'fullUrl': f'{settings.FHIR_BASE_URL}/{resource_type}/{resource["id"]}',
                'resource': resource,
                'search': {'mode': 'match'},
            }
            for resource in resources
        ],
    }
