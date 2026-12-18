from django.contrib import admin

from apps.core.models import ClockState


class ReadOnlyModelAdmin(admin.ModelAdmin):
    """Dev-only read-only view for financial, terms, and audit tables."""

    actions = None

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


admin.site.register(ClockState)
