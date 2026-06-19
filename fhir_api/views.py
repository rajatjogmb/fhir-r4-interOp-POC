from django.conf import settings
from django.db.models import Q
from django.http import Http404
from django.utils import timezone
from drf_spectacular.utils import OpenApiParameter, OpenApiResponse, extend_schema, extend_schema_view
from rest_framework import status
from rest_framework.parsers import JSONParser
from rest_framework.response import Response
from rest_framework.views import APIView

from .exceptions import operation_outcome
from .hapi import HAPIFHIRClient
from .models import FHIRResource
from .parsers import FHIRJSONParser
from .serializers import (
    CapabilityStatementSchemaSerializer,
    FHIRBundleSchemaSerializer,
    FHIRDocumentSchemaSerializer,
    FHIRResourceSerializer,
)
from .services import search_bundle
from .validators import SUPPORTED_RESOURCE_TYPES


def _get_resource(resource_type, resource_id):
    try:
        return FHIRResource.objects.get(resource_type=resource_type, id=resource_id)
    except FHIRResource.DoesNotExist as exc:
        raise Http404(f'{resource_type}/{resource_id} was not found.') from exc


def _apply_search(queryset, resource_type, params):
    if resource_type == 'Patient':
        if params.get('family'):
            queryset = queryset.filter(family_name__icontains=params['family'])
        if params.get('given'):
            queryset = queryset.filter(given_name__icontains=params['given'])
        if params.get('name'):
            queryset = queryset.filter(
                Q(family_name__icontains=params['name']) | Q(given_name__icontains=params['name'])
            )
        if params.get('gender'):
            queryset = queryset.filter(gender=params['gender'])
        if params.get('birthdate'):
            queryset = queryset.filter(birth_date=params['birthdate'])
    else:
        patient = params.get('patient') or params.get('subject')
        if patient:
            reference = patient if patient.startswith('Patient/') else f'Patient/{patient}'
            queryset = queryset.filter(patient_reference=reference)
        if params.get('status'):
            queryset = queryset.filter(status=params['status'])
        if params.get('code'):
            queryset = queryset.filter(code=params['code'])
    return queryset


@extend_schema_view(
    get=extend_schema(
        operation_id='fhir_capability_statement',
        summary='Read the local FHIR capability statement',
        responses={200: CapabilityStatementSchemaSerializer},
        tags=['FHIR metadata'],
    ),
)
class CapabilityStatementView(APIView):
    serializer_class = CapabilityStatementSchemaSerializer

    def get(self, request):
        resources = []
        for resource_type in SUPPORTED_RESOURCE_TYPES:
            resources.append({
                'type': resource_type,
                'interaction': [
                    {'code': code}
                    for code in ('read', 'search-type', 'create', 'update', 'delete')
                ],
                'versioning': 'versioned-update',
            })
        return Response({
            'resourceType': 'CapabilityStatement',
            'status': 'active',
            'date': timezone.now().date().isoformat(),
            'kind': 'instance',
            'fhirVersion': '4.0.1',
            'format': ['json'],
            'rest': [{'mode': 'server', 'resource': resources}],
        })


@extend_schema_view(
    get=extend_schema(
        summary='Search resources',
        description='Returns matching resources in a FHIR searchset Bundle.',
        parameters=[
            OpenApiParameter('family', str, description='Patient family name'),
            OpenApiParameter('given', str, description='Patient given name'),
            OpenApiParameter('name', str, description='Patient family or given name'),
            OpenApiParameter('gender', str, description='Patient administrative gender'),
            OpenApiParameter('birthdate', str, description='Patient birth date (YYYY-MM-DD)'),
            OpenApiParameter('patient', str, description='Patient id or Patient/id reference'),
            OpenApiParameter('subject', str, description='Patient id or Patient/id reference'),
            OpenApiParameter('status', str, description='FHIR resource status'),
            OpenApiParameter('code', str, description='Terminology code'),
        ],
        responses={200: FHIRBundleSchemaSerializer},
        tags=['Local FHIR'],
    ),
    post=extend_schema(
        summary='Create a resource',
        request=FHIRDocumentSchemaSerializer,
        responses={
            201: FHIRDocumentSchemaSerializer,
            400: OpenApiResponse(description='FHIR OperationOutcome'),
        },
        tags=['Local FHIR'],
    ),
)
class ResourceListCreateView(APIView):
    serializer_class = FHIRDocumentSchemaSerializer
    parser_classes = [FHIRJSONParser, JSONParser]

    def get(self, request, resource_type):
        queryset = FHIRResource.objects.filter(resource_type=resource_type)
        queryset = _apply_search(queryset, resource_type, request.query_params)
        return Response(search_bundle(request, resource_type, queryset))

    def post(self, request, resource_type):
        serializer = FHIRResourceSerializer(
            data=request.data,
            context={'resource_type': resource_type},
        )
        serializer.is_valid(raise_exception=True)
        instance = serializer.save()
        response = Response(instance.resource, status=status.HTTP_201_CREATED)
        response['Location'] = f'{settings.FHIR_BASE_URL}/{resource_type}/{instance.id}/_history/{instance.version}'
        response['ETag'] = f'W/"{instance.version}"'
        response['Last-Modified'] = instance.resource['meta']['lastUpdated']
        return response


@extend_schema_view(
    get=extend_schema(
        summary='Read a resource',
        responses={200: FHIRDocumentSchemaSerializer, 404: OpenApiResponse(description='FHIR OperationOutcome')},
        tags=['Local FHIR'],
    ),
    put=extend_schema(
        summary='Update a resource',
        request=FHIRDocumentSchemaSerializer,
        parameters=[
            OpenApiParameter(
                'If-Match',
                str,
                location=OpenApiParameter.HEADER,
                description='Optional weak ETag, for example W/"1".',
            ),
        ],
        responses={
            200: FHIRDocumentSchemaSerializer,
            400: OpenApiResponse(description='FHIR OperationOutcome'),
            412: OpenApiResponse(description='Version conflict OperationOutcome'),
        },
        tags=['Local FHIR'],
    ),
    delete=extend_schema(
        summary='Delete a resource',
        responses={204: None, 404: OpenApiResponse(description='FHIR OperationOutcome')},
        tags=['Local FHIR'],
    ),
)
class ResourceDetailView(APIView):
    serializer_class = FHIRDocumentSchemaSerializer
    parser_classes = [FHIRJSONParser, JSONParser]

    def get(self, request, resource_type, resource_id):
        instance = _get_resource(resource_type, resource_id)
        response = Response(instance.resource)
        response['ETag'] = f'W/"{instance.version}"'
        response['Last-Modified'] = instance.resource['meta']['lastUpdated']
        return response

    def put(self, request, resource_type, resource_id):
        instance = _get_resource(resource_type, resource_id)
        if_match = request.headers.get('If-Match')
        if if_match and if_match != f'W/"{instance.version}"':
            return Response(
                operation_outcome('Version conflict: If-Match does not match the current version.', code='conflict'),
                status=status.HTTP_412_PRECONDITION_FAILED,
            )
        serializer = FHIRResourceSerializer(
            instance,
            data=request.data,
            context={'resource_type': resource_type, 'resource_id': resource_id},
        )
        serializer.is_valid(raise_exception=True)
        instance = serializer.save()
        response = Response(instance.resource)
        response['ETag'] = f'W/"{instance.version}"'
        response['Last-Modified'] = instance.resource['meta']['lastUpdated']
        return response

    def delete(self, request, resource_type, resource_id):
        instance = _get_resource(resource_type, resource_id)
        instance.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


@extend_schema_view(
    get=extend_schema(
        summary='Read or search the HAPI FHIR R4 sandbox',
        responses={200: FHIRDocumentSchemaSerializer},
        tags=['HAPI sandbox'],
    ),
    post=extend_schema(
        summary='Create a resource in the HAPI sandbox',
        request=FHIRDocumentSchemaSerializer,
        responses={200: FHIRDocumentSchemaSerializer, 201: FHIRDocumentSchemaSerializer},
        tags=['HAPI sandbox'],
    ),
    put=extend_schema(
        summary='Update a resource in the HAPI sandbox',
        request=FHIRDocumentSchemaSerializer,
        responses={200: FHIRDocumentSchemaSerializer, 201: FHIRDocumentSchemaSerializer},
        tags=['HAPI sandbox'],
    ),
    delete=extend_schema(
        summary='Delete a resource from the HAPI sandbox',
        responses={200: FHIRDocumentSchemaSerializer, 204: None},
        tags=['HAPI sandbox'],
    ),
)
class HAPIProxyView(APIView):
    serializer_class = FHIRDocumentSchemaSerializer
    parser_classes = [FHIRJSONParser, JSONParser]
    client_class = HAPIFHIRClient

    def _forward(self, request, method, resource_type=None, resource_id=None):
        upstream_resource_type = resource_type
        if method == 'GET' and resource_type is None and resource_id is None:
            upstream_resource_type = 'metadata'
        payload = request.data if method in ('POST', 'PUT') else None
        params = list(request.query_params.lists()) if method == 'GET' else None
        data, upstream_status, headers = self.client_class().request(
            method,
            resource_type=upstream_resource_type,
            resource_id=resource_id,
            params=params,
            payload=payload,
        )
        response = Response(data, status=upstream_status)
        for header in ('Location', 'ETag', 'Last-Modified'):
            if headers.get(header):
                response[header] = headers[header]
        return response

    def get(self, request, resource_type=None, resource_id=None):
        return self._forward(request, 'GET', resource_type, resource_id)

    def post(self, request, resource_type=None, resource_id=None):
        return self._forward(request, 'POST', resource_type)

    def put(self, request, resource_type=None, resource_id=None):
        return self._forward(request, 'PUT', resource_type, resource_id)

    def delete(self, request, resource_type=None, resource_id=None):
        return self._forward(request, 'DELETE', resource_type, resource_id)
