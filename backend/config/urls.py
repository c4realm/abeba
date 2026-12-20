from django.conf import settings
from django.urls import include, path

from apps.core.views import OpenAPISchema

urlpatterns = [
    path('api/v1/schema/', OpenAPISchema.as_view(), name='openapi-schema'),
    path('api/v1/', include('apps.core.urls')),
    path('api/v1/auth/', include('apps.accounts.urls')),
    path('api/v1/groups/', include('apps.groups.urls')),
    path('api/v1/', include('apps.cycles.urls')),
    path('api/v1/', include('apps.money.urls')),
]

if settings.ADMIN_ENABLED:
    from django.contrib import admin

    urlpatterns = [path('admin/', admin.site.urls), *urlpatterns]
