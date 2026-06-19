from unittest.mock import Mock, patch

from django.test import TestCase
from rest_framework.test import APIClient

from fhir_api.models import FHIRResource


class FHIRAPITests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.patient = {
            'resourceType': 'Patient',
            'identifier': [{'system': 'https://example.org/mrn', 'value': 'MRN-1001'}],
            'active': True,
            'name': [{'use': 'official', 'family': 'Sharma', 'given': ['Asha']}],
            'gender': 'female',
            'birthDate': '1990-04-12',
        }

    def create_patient(self):
        response = self.client.post(
            '/fhir/Patient',
            self.patient,
            format='json',
            HTTP_ACCEPT='application/fhir+json',
        )
        self.assertEqual(response.status_code, 201)
        return response.json()

    def test_create_read_search_update_and_delete_patient(self):
        patient = self.create_patient()
        resource_id = patient['id']
        self.assertEqual(patient['meta']['versionId'], '1')
        self.assertEqual(FHIRResource.objects.get().family_name, 'Sharma')

        response = self.client.get(f'/fhir/Patient/{resource_id}')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['ETag'], 'W/"1"')

        response = self.client.get('/fhir/Patient?family=shar')
        bundle = response.json()
        self.assertEqual(bundle['resourceType'], 'Bundle')
        self.assertEqual(bundle['total'], 1)

        patient['active'] = False
        response = self.client.put(
            f'/fhir/Patient/{resource_id}',
            patient,
            format='json',
            HTTP_IF_MATCH='W/"1"',
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['meta']['versionId'], '2')

        response = self.client.delete(f'/fhir/Patient/{resource_id}')
        self.assertEqual(response.status_code, 204)
        self.assertFalse(FHIRResource.objects.exists())

    def test_observation_and_medication_request_patient_search(self):
        patient = self.create_patient()
        patient_reference = f'Patient/{patient["id"]}'
        observation = {
            'resourceType': 'Observation',
            'status': 'final',
            'category': [{
                'coding': [{
                    'system': 'http://terminology.hl7.org/CodeSystem/observation-category',
                    'code': 'vital-signs',
                }],
            }],
            'code': {
                'coding': [{'system': 'http://loinc.org', 'code': '8867-4', 'display': 'Heart rate'}],
            },
            'subject': {'reference': patient_reference},
            'effectiveDateTime': '2026-06-19T10:30:00Z',
            'valueQuantity': {
                'value': 72,
                'unit': 'beats/minute',
                'system': 'http://unitsofmeasure.org',
                'code': '/min',
            },
        }
        medication_request = {
            'resourceType': 'MedicationRequest',
            'status': 'active',
            'intent': 'order',
            'medicationCodeableConcept': {
                'coding': [{
                    'system': 'http://www.nlm.nih.gov/research/umls/rxnorm',
                    'code': '860975',
                    'display': 'Metformin 500 MG Oral Tablet',
                }],
            },
            'subject': {'reference': patient_reference},
            'authoredOn': '2026-06-19',
            'dosageInstruction': [{'text': 'Take one tablet twice daily with meals.'}],
        }

        self.assertEqual(self.client.post('/fhir/Observation', observation, format='json').status_code, 201)
        self.assertEqual(
            self.client.post('/fhir/MedicationRequest', medication_request, format='json').status_code,
            201,
        )
        self.assertEqual(
            self.client.get(f'/fhir/Observation?patient={patient["id"]}&code=8867-4').json()['total'],
            1,
        )
        self.assertEqual(
            self.client.get(f'/fhir/MedicationRequest?patient={patient["id"]}&status=active').json()['total'],
            1,
        )

    def test_invalid_resource_returns_operation_outcome(self):
        response = self.client.post(
            '/fhir/Observation',
            {'resourceType': 'Observation', 'status': 'not-a-real-status'},
            format='json',
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()['resourceType'], 'OperationOutcome')

    def test_if_match_conflict(self):
        patient = self.create_patient()
        response = self.client.put(
            f'/fhir/Patient/{patient["id"]}',
            patient,
            format='json',
            HTTP_IF_MATCH='W/"99"',
        )
        self.assertEqual(response.status_code, 412)
        self.assertEqual(response.json()['issue'][0]['code'], 'conflict')

    def test_openapi_schema_and_swagger_ui(self):
        schema_response = self.client.get('/api/schema/', HTTP_ACCEPT='application/json')
        self.assertEqual(schema_response.status_code, 200)
        self.assertEqual(schema_response.json()['openapi'], '3.0.3')

        docs_response = self.client.get('/api/docs/')
        self.assertEqual(docs_response.status_code, 200)
        self.assertContains(docs_response, 'swagger-ui')

    @patch('fhir_api.views.HAPIFHIRClient.request')
    def test_hapi_proxy_forwards_search(self, request_mock):
        request_mock.return_value = (
            {'resourceType': 'Bundle', 'type': 'searchset', 'total': 0},
            200,
            {},
        )
        response = self.client.get('/integrations/hapi/Patient?family=Sharma')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['resourceType'], 'Bundle')
        request_mock.assert_called_once()

    @patch('fhir_api.hapi.urlopen')
    def test_hapi_client_accepts_fhir_json(self, urlopen_mock):
        response_context = Mock()
        response_context.read.return_value = b'{"resourceType":"CapabilityStatement"}'
        response_context.status = 200
        response_context.headers = {}
        urlopen_mock.return_value.__enter__.return_value = response_context

        response = self.client.get('/integrations/hapi/metadata')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['resourceType'], 'CapabilityStatement')
