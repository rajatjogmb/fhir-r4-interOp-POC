from rest_framework.parsers import JSONParser


class FHIRJSONParser(JSONParser):
    media_type = 'application/fhir+json'
