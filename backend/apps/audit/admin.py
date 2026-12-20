from django.contrib import admin

from apps.audit.models import AuditEvent, SecurityEvent
from apps.core.admin import ReadOnlyModelAdmin

admin.site.register([AuditEvent, SecurityEvent], ReadOnlyModelAdmin)
