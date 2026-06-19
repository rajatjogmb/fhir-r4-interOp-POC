# ADR 0001: Store canonical FHIR JSON with relational search projections

- Status: Accepted
- Date: 2026-06-19

## Context

The POC must read and write FHIR R4 JSON for several structurally rich resources, preserve unfamiliar elements and extensions, offer basic searches, and remain small enough to teach and change quickly.

Mapping every FHIR element to normalized Django models would create a large object graph, make choice elements such as `value[x]` awkward, and discard unmodeled extensions. Storing only opaque JSON would preserve the payload but make ordinary database searches inefficient and obscure.

## Decision

Use one `FHIRResource` model with:

- The full FHIR resource in a Django `JSONField` as the canonical representation.
- `resource_type`, identifier, version, and timestamps as resource-management columns.
- A small set of relational projections for demonstrated searches: patient reference, status, code, Patient name, gender, and birth date.
- Resource-specific validation in the API boundary.
- DRF views that expose FHIR-shaped endpoints, Bundles, OperationOutcomes, media types, and version headers.
- A separate HTTP client for the HAPI FHIR sandbox so external transport concerns do not leak into persistence code.

The server owns local `id`, `meta.versionId`, and `meta.lastUpdated`. Updates replace the canonical JSON document and recompute every search projection in one database transaction.

## Consequences

### Positive

- Unknown FHIR elements and extensions survive a read/write cycle.
- The schema stays compact while supporting useful indexed searches.
- Adding a resource type does not require reproducing its complete FHIR schema in Django.
- Local persistence and external HAPI interaction stay independently testable.
- The representation returned by the API closely matches the representation received.

### Negative

- Database constraints cannot enforce the complete FHIR specification.
- Search projections duplicate data and must be recomputed reliably.
- Queries outside the projected fields require JSON queries or new projections.
- Cross-resource referential integrity is validated only superficially in this POC.
- A generic table is less expressive to Django code than dedicated domain models.

## Alternatives considered

### Fully normalized Django models

Rejected for the POC because FHIR R4 is broad, deeply nested, extension-friendly, and full of repeating and polymorphic elements. This approach would take much longer and still risk an incomplete representation.

### Opaque JSON only

Rejected because basic Patient and clinical searches are core to demonstrating FHIR REST behavior and would become database-specific or inefficient.

### Third-party FHIR model package as the persistence model

Not selected for the initial POC. Such packages can provide broader validation but introduce version compatibility, upgrade, and serialization coupling. A production iteration should evaluate a maintained R4 validator at the boundary while retaining a persistence strategy chosen for application needs.

### Use HAPI FHIR as the only data store

Rejected because the learning objective explicitly includes implementing a Django REST API that reads and writes FHIR JSON. HAPI is retained as an integration target and interoperability sandbox.

## Follow-up decisions

Production work should separately decide the supported implementation guide (such as US Core), terminology service, SMART-on-FHIR authorization model, audit/provenance design, tenancy model, paging/history semantics, and whether PostgreSQL JSON indexes or a dedicated FHIR server should replace SQLite.
