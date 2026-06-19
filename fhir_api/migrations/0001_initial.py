# Generated manually for the FHIR R4 POC.

from django.db import migrations, models


class Migration(migrations.Migration):
    initial = True

    dependencies = []

    operations = [
        migrations.CreateModel(
            name='FHIRResource',
            fields=[
                ('id', models.CharField(editable=False, max_length=64, primary_key=True, serialize=False)),
                ('resource_type', models.CharField(choices=[('Patient', 'Patient'), ('Observation', 'Observation'), ('Encounter', 'Encounter'), ('MedicationRequest', 'Medication Request')], max_length=32)),
                ('resource', models.JSONField()),
                ('version', models.PositiveIntegerField(default=1)),
                ('patient_reference', models.CharField(blank=True, db_index=True, max_length=128)),
                ('status', models.CharField(blank=True, db_index=True, max_length=32)),
                ('code', models.CharField(blank=True, db_index=True, max_length=128)),
                ('family_name', models.CharField(blank=True, db_index=True, max_length=128)),
                ('given_name', models.CharField(blank=True, db_index=True, max_length=128)),
                ('gender', models.CharField(blank=True, db_index=True, max_length=16)),
                ('birth_date', models.DateField(blank=True, db_index=True, null=True)),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('updated_at', models.DateTimeField(auto_now=True)),
            ],
            options={
                'ordering': ['-updated_at'],
                'indexes': [
                    models.Index(fields=['resource_type', 'updated_at'], name='fhir_api_fh_resourc_5a5e06_idx'),
                    models.Index(fields=['resource_type', 'patient_reference'], name='fhir_api_fh_resourc_e17e31_idx'),
                    models.Index(fields=['resource_type', 'status'], name='fhir_api_fh_resourc_b52a19_idx'),
                ],
            },
        ),
    ]
