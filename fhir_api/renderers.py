from rest_framework.renderers import JSONRenderer


class FHIRJSONRenderer(JSONRenderer):
    media_type = 'application/fhir+json'
    format = 'fhir-json'
