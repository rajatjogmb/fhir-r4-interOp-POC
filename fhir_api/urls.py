from django.urls import path

from .validators import SUPPORTED_RESOURCE_TYPES
from .views import CapabilityStatementView, HAPIProxyView, ResourceDetailView, ResourceListCreateView


urlpatterns = [
    path('fhir/metadata', CapabilityStatementView.as_view(), name='capability-statement'),
    path('integrations/hapi/metadata', HAPIProxyView.as_view(), name='hapi-metadata'),
]

for resource_type in SUPPORTED_RESOURCE_TYPES:
    urlpatterns.extend([
        path(
            f'fhir/{resource_type}',
            ResourceListCreateView.as_view(),
            {'resource_type': resource_type},
            name=f'{resource_type.lower()}-list',
        ),
        path(
            f'fhir/{resource_type}/<str:resource_id>',
            ResourceDetailView.as_view(),
            {'resource_type': resource_type},
            name=f'{resource_type.lower()}-detail',
        ),
        path(
            f'integrations/hapi/{resource_type}',
            HAPIProxyView.as_view(),
            {'resource_type': resource_type},
            name=f'hapi-{resource_type.lower()}-list',
        ),
        path(
            f'integrations/hapi/{resource_type}/<str:resource_id>',
            HAPIProxyView.as_view(),
            {'resource_type': resource_type},
            name=f'hapi-{resource_type.lower()}-detail',
        ),
    ])
