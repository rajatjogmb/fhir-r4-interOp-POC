from django.contrib import admin

from .models import FHIRResource


@admin.register(FHIRResource)
class FHIRResourceAdmin(admin.ModelAdmin):
    list_display = ('id', 'resource_type', 'status', 'patient_reference', 'version', 'updated_at')
    list_filter = ('resource_type', 'status')
    search_fields = ('id', 'patient_reference', 'family_name', 'given_name', 'code')
    readonly_fields = ('created_at', 'updated_at')
