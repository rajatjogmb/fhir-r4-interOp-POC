import re
from datetime import date

from rest_framework.exceptions import ValidationError


SUPPORTED_RESOURCE_TYPES = ('Patient', 'Observation', 'Encounter', 'MedicationRequest')
FHIR_ID_PATTERN = re.compile(r'^[A-Za-z0-9\-.]{1,64}$')
REFERENCE_PATTERN = re.compile(r'^[A-Za-z][A-Za-z0-9]*/[A-Za-z0-9\-.]{1,64}$')

OBSERVATION_STATUSES = {
    'registered', 'preliminary', 'final', 'amended', 'corrected',
    'cancelled', 'entered-in-error', 'unknown',
}
ENCOUNTER_STATUSES = {
    'planned', 'arrived', 'triaged', 'in-progress', 'onleave',
    'finished', 'cancelled', 'entered-in-error', 'unknown',
}
MEDICATION_REQUEST_STATUSES = {
    'active', 'on-hold', 'cancelled', 'completed',
    'entered-in-error', 'stopped', 'draft', 'unknown',
}
MEDICATION_REQUEST_INTENTS = {
    'proposal', 'plan', 'order', 'original-order', 'reflex-order',
    'filler-order', 'instance-order', 'option',
}
GENDERS = {'male', 'female', 'other', 'unknown'}


def _require(resource, field):
    if field not in resource or resource[field] in (None, '', [], {}):
        raise ValidationError({field: 'This FHIR element is required.'})


def _validate_reference(resource, field, required=False, expected_type=None):
    if required:
        _require(resource, field)
    reference = resource.get(field, {}).get('reference') if isinstance(resource.get(field), dict) else None
    if not reference:
        if required:
            raise ValidationError({field: 'A reference value is required.'})
        return
    if reference.startswith('#') or reference.startswith('http://') or reference.startswith('https://'):
        return
    if not REFERENCE_PATTERN.fullmatch(reference):
        raise ValidationError({field: 'Reference must look like ResourceType/id.'})
    if expected_type and not reference.startswith(f'{expected_type}/'):
        raise ValidationError({field: f'Reference must point to {expected_type}.'})


def _validate_codeable_concept(resource, field):
    concept = resource.get(field)
    if not isinstance(concept, dict):
        raise ValidationError({field: 'Must be a FHIR CodeableConcept object.'})
    codings = concept.get('coding', [])
    if not concept.get('text') and not any(item.get('code') for item in codings if isinstance(item, dict)):
        raise ValidationError({field: 'Provide text or at least one coding.code.'})


def validate_resource(resource, expected_type, resource_id=None):
    if not isinstance(resource, dict):
        raise ValidationError('FHIR resource must be a JSON object.')
    if expected_type not in SUPPORTED_RESOURCE_TYPES:
        raise ValidationError(f'Unsupported resource type: {expected_type}.')
    if resource.get('resourceType') != expected_type:
        raise ValidationError({
            'resourceType': f'Must be "{expected_type}".',
        })
    if resource.get('id') and not FHIR_ID_PATTERN.fullmatch(str(resource['id'])):
        raise ValidationError({'id': 'Must contain 1-64 letters, digits, hyphens, or periods.'})
    if resource_id and resource.get('id') not in (None, resource_id):
        raise ValidationError({'id': 'Body id must match the id in the request URL.'})

    if expected_type == 'Patient':
        gender = resource.get('gender')
        if gender and gender not in GENDERS:
            raise ValidationError({'gender': f'Must be one of: {", ".join(sorted(GENDERS))}.'})
        if resource.get('birthDate'):
            try:
                date.fromisoformat(resource['birthDate'])
            except (TypeError, ValueError):
                raise ValidationError({'birthDate': 'Must be an ISO 8601 date (YYYY-MM-DD).'}) from None

    elif expected_type == 'Observation':
        _require(resource, 'status')
        _require(resource, 'code')
        if resource['status'] not in OBSERVATION_STATUSES:
            raise ValidationError({'status': 'Invalid Observation status.'})
        _validate_codeable_concept(resource, 'code')
        _validate_reference(resource, 'subject', expected_type='Patient')

    elif expected_type == 'Encounter':
        _require(resource, 'status')
        _require(resource, 'class')
        if resource['status'] not in ENCOUNTER_STATUSES:
            raise ValidationError({'status': 'Invalid Encounter status.'})
        encounter_class = resource['class']
        if not isinstance(encounter_class, dict) or not encounter_class.get('code'):
            raise ValidationError({'class': 'Must be a Coding with a code.'})
        _validate_reference(resource, 'subject', expected_type='Patient')

    elif expected_type == 'MedicationRequest':
        _require(resource, 'status')
        _require(resource, 'intent')
        _validate_reference(resource, 'subject', required=True, expected_type='Patient')
        if resource['status'] not in MEDICATION_REQUEST_STATUSES:
            raise ValidationError({'status': 'Invalid MedicationRequest status.'})
        if resource['intent'] not in MEDICATION_REQUEST_INTENTS:
            raise ValidationError({'intent': 'Invalid MedicationRequest intent.'})
        choices = [key for key in ('medicationCodeableConcept', 'medicationReference') if key in resource]
        if len(choices) != 1:
            raise ValidationError({
                'medication[x]': 'Provide exactly one of medicationCodeableConcept or medicationReference.',
            })
        if choices[0] == 'medicationCodeableConcept':
            _validate_codeable_concept(resource, choices[0])

    return resource
