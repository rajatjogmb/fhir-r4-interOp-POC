# Django FHIR R4 REST API POC

A small, runnable interoperability service that accepts and returns FHIR R4 JSON for Patient, Observation, Encounter, and MedicationRequest resources. It also exposes a controlled pass-through to the public HAPI FHIR R4 test server.

This is a learning POC, not a production clinical system. It has no authentication, authorization, consent enforcement, audit trail, terminology service, or HIPAA security controls.

## What is included

- Django 6 and Django REST Framework
- FHIR-style create, read, update, delete, and type-level search
- `application/fhir+json` parsing and rendering
- Search results represented as FHIR `Bundle` resources
- Validation errors represented as FHIR `OperationOutcome` resources
- Server-managed `id`, `meta.versionId`, and `meta.lastUpdated`
- Weak ETags and optimistic concurrency with `If-Match`
- HAPI FHIR public sandbox integration
- SQLite persistence, migrations, admin registration, examples, and automated tests
- A FHIR `CapabilityStatement` at `/fhir/metadata`
- OpenAPI 3 schema and interactive Swagger UI

## Quick start

Python 3.12+ is recommended.

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python manage.py migrate
python manage.py runserver
```

Then inspect the capability statement:

```bash
curl -H 'Accept: application/fhir+json' \
  http://localhost:8000/fhir/metadata
```

Interactive Swagger documentation is available at:

```text
http://localhost:8000/api/docs/
```

The raw OpenAPI 3 schema is available at `/api/schema/`.

Run the tests with:

```bash
python manage.py test
```

Configuration is read from environment variables. See [.env.example](.env.example); Django does not load that file automatically.

## Local FHIR endpoints

| Resource | Collection endpoint | Instance endpoint |
|---|---|---|
| Patient | `/fhir/Patient` | `/fhir/Patient/{id}` |
| Observation | `/fhir/Observation` | `/fhir/Observation/{id}` |
| Encounter | `/fhir/Encounter` | `/fhir/Encounter/{id}` |
| MedicationRequest | `/fhir/MedicationRequest` | `/fhir/MedicationRequest/{id}` |

Each collection supports `GET` search and `POST` create. Each instance supports `GET`, `PUT`, and `DELETE`.

This POC implements a useful subset of FHIR search:

| Resource | Search parameters |
|---|---|
| Patient | `family`, `given`, `name`, `gender`, `birthdate` |
| Observation | `patient`/`subject`, `status`, `code` |
| Encounter | `patient`/`subject`, `status`, `code` |
| MedicationRequest | `patient`/`subject`, `status`, `code` |

FHIR search supports much more than this POC. Unsupported parameters are currently ignored.

## Example workflow

Create a patient:

```bash
curl -i -X POST http://localhost:8000/fhir/Patient \
  -H 'Content-Type: application/fhir+json' \
  -H 'Accept: application/fhir+json' \
  --data @examples/patient.json
```

Copy the returned `id`, replace `REPLACE_WITH_PATIENT_ID` in the other example files, and create clinical resources:

```bash
curl -X POST http://localhost:8000/fhir/Observation \
  -H 'Content-Type: application/fhir+json' \
  --data @examples/observation.json

curl -X POST http://localhost:8000/fhir/Encounter \
  -H 'Content-Type: application/fhir+json' \
  --data @examples/encounter.json

curl -X POST http://localhost:8000/fhir/MedicationRequest \
  -H 'Content-Type: application/fhir+json' \
  --data @examples/medication-request.json
```

Search:

```bash
curl 'http://localhost:8000/fhir/Patient?family=Sharma'
curl 'http://localhost:8000/fhir/Observation?patient=PATIENT_ID&code=8867-4'
curl 'http://localhost:8000/fhir/MedicationRequest?patient=PATIENT_ID&status=active'
```

Use the `ETag` returned by a read to prevent lost updates:

```bash
curl -X PUT http://localhost:8000/fhir/Patient/PATIENT_ID \
  -H 'Content-Type: application/fhir+json' \
  -H 'If-Match: W/"1"' \
  --data @updated-patient.json
```

## HAPI FHIR sandbox integration

The integration routes mirror the four supported resource types:

```text
GET  /integrations/hapi/metadata
GET  /integrations/hapi/Patient?family=Smith
POST /integrations/hapi/Patient
GET  /integrations/hapi/Patient/{id}
PUT  /integrations/hapi/Patient/{id}
DELETE /integrations/hapi/Patient/{id}
```

By default these calls are forwarded to `https://hapi.fhir.org/baseR4`. Override `HAPI_FHIR_BASE_URL` for another R4 server.

The HAPI endpoint is a public test sandbox. Its data is shared, may be reset, and must never contain PHI, secrets, or real patient information.

Direct sandbox example:

```bash
curl -H 'Accept: application/fhir+json' \
  'http://localhost:8000/integrations/hapi/Patient?_count=5'
```

## FHIR resource-to-model mapping

All resources are stored in one `FHIRResource` table. The complete JSON document remains authoritative; selected elements are duplicated into columns only for local indexing and search.

| FHIR element | Django field | Notes |
|---|---|---|
| `Resource.id` | `id` | UUID-shaped string assigned by this server on create |
| `Resource.resourceType` | `resource_type` | Limited to the four POC resource types |
| Entire resource | `resource` | `JSONField`; preserves nested elements and extensions |
| `meta.versionId` | `version` | Incremented on every local update |
| `meta.lastUpdated` | `updated_at` plus JSON metadata | Django timestamp and FHIR instant |
| `Observation.subject.reference` | `patient_reference` | Also used for Encounter and MedicationRequest |
| `*.status` | `status` | Search projection for clinical resources |
| `Observation.code.coding[0].code` | `code` | First available coding; MedicationRequest maps medication coding |
| `Patient.name[0].family` | `family_name` | Search projection |
| `Patient.name[0].given[0]` | `given_name` | Search projection |
| `Patient.gender` | `gender` | Search projection |
| `Patient.birthDate` | `birth_date` | ISO date projection |

The model intentionally does not create a relational column for every FHIR element. See [ADR 0001](docs/adr/0001-store-fhir-json-with-search-projections.md).

## Validation scope

The API checks `resourceType`, FHIR id shape, core required fields for Observation, Encounter, and MedicationRequest, common status/intent value sets, Patient gender/date shape, basic CodeableConcept structure, and Patient reference shape.

It is not a complete FHIR validator. A production path should add profile-aware validation (for example US Core), terminology validation, invariant evaluation, reference integrity, and validation against published StructureDefinitions.

## Project structure

```text
fhir_api/
  hapi.py          HAPI HTTP client
  models.py        JSON document plus search projections
  serializers.py   DRF resource serialization
  services.py      persistence, metadata, and Bundle construction
  validators.py    focused R4 validation
  views.py         local and HAPI API endpoints
  tests/           API and integration-boundary tests
examples/          sample FHIR R4 JSON
docs/adr/          architecture decisions
```

## Production gaps

Before handling regulated or identifiable health data, add OAuth 2.0/SMART on FHIR, scoped authorization, tenant isolation, TLS, encrypted storage and backups, immutable audit/provenance, consent and break-glass policies, rate limiting, input limits, structured observability with PHI redaction, profile/terminology validation, database-level reference strategy, pagination, full FHIR search semantics, history endpoints, conditional operations, and a formal security/compliance review.

## References

- [HL7 FHIR R4 specification](https://hl7.org/fhir/R4/)
- [FHIR R4 RESTful API](https://hl7.org/fhir/R4/http.html)
- [Patient](https://hl7.org/fhir/R4/patient.html)
- [Observation](https://hl7.org/fhir/R4/observation.html)
- [Encounter](https://hl7.org/fhir/R4/encounter.html)
- [MedicationRequest](https://hl7.org/fhir/R4/medicationrequest.html)
- [HAPI FHIR public R4 sandbox](https://hapi.fhir.org/baseR4/)

## Publishing to GitHub

After creating an empty repository in your GitHub account:

```bash
git init
git add .
git commit -m "Build Django FHIR R4 REST API POC"
git branch -M main
git remote add origin git@github.com:YOUR_ACCOUNT/YOUR_REPOSITORY.git
git push -u origin main
```
