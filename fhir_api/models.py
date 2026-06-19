import uuid

from django.db import models


class FHIRResource(models.Model):
    class ResourceType(models.TextChoices):
        PATIENT = 'Patient'
        OBSERVATION = 'Observation'
        ENCOUNTER = 'Encounter'
        MEDICATION_REQUEST = 'MedicationRequest'

    id = models.CharField(primary_key=True, max_length=64, editable=False)
    resource_type = models.CharField(max_length=32, choices=ResourceType.choices)
    resource = models.JSONField()
    version = models.PositiveIntegerField(default=1)
    patient_reference = models.CharField(max_length=128, blank=True, db_index=True)
    status = models.CharField(max_length=32, blank=True, db_index=True)
    code = models.CharField(max_length=128, blank=True, db_index=True)
    family_name = models.CharField(max_length=128, blank=True, db_index=True)
    given_name = models.CharField(max_length=128, blank=True, db_index=True)
    gender = models.CharField(max_length=16, blank=True, db_index=True)
    birth_date = models.DateField(null=True, blank=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=['resource_type', 'updated_at']),
            models.Index(fields=['resource_type', 'patient_reference']),
            models.Index(fields=['resource_type', 'status']),
        ]
        ordering = ['-updated_at']

    @staticmethod
    def new_id():
        return str(uuid.uuid4())

    def __str__(self):
        return f'{self.resource_type}/{self.id}'
