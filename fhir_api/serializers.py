from rest_framework import serializers

from .services import create_resource, update_resource
from .validators import validate_resource


class FHIRDocumentSchemaSerializer(serializers.Serializer):
    """Schema representation for polymorphic FHIR JSON documents."""

    resourceType = serializers.ChoiceField(
        choices=('Patient', 'Observation', 'Encounter', 'MedicationRequest'),
        help_text='FHIR R4 resource type.',
    )
    id = serializers.CharField(required=False, read_only=True)
    meta = serializers.JSONField(required=False, read_only=True)


class FHIRBundleSchemaSerializer(serializers.Serializer):
    resourceType = serializers.CharField(default='Bundle', read_only=True)
    type = serializers.CharField(default='searchset', read_only=True)
    total = serializers.IntegerField(read_only=True)
    link = serializers.ListField(child=serializers.JSONField(), read_only=True)
    entry = serializers.ListField(child=serializers.JSONField(), read_only=True)


class CapabilityStatementSchemaSerializer(serializers.Serializer):
    resourceType = serializers.CharField(default='CapabilityStatement', read_only=True)
    status = serializers.CharField(read_only=True)
    date = serializers.DateField(read_only=True)
    kind = serializers.CharField(read_only=True)
    fhirVersion = serializers.CharField(read_only=True)
    format = serializers.ListField(child=serializers.CharField(), read_only=True)
    rest = serializers.ListField(child=serializers.JSONField(), read_only=True)


class FHIRResourceSerializer(serializers.Serializer):
    def to_internal_value(self, data):
        if not isinstance(data, dict):
            raise serializers.ValidationError('FHIR resource must be a JSON object.')
        return dict(data)

    def validate(self, attrs):
        return validate_resource(
            attrs,
            self.context['resource_type'],
            self.context.get('resource_id'),
        )

    def create(self, validated_data):
        return create_resource(self.context['resource_type'], validated_data)

    def update(self, instance, validated_data):
        return update_resource(instance, validated_data)

    def to_representation(self, instance):
        return instance.resource
