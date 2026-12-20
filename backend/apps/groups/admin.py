from django.contrib import admin

from apps.core.admin import ReadOnlyModelAdmin
from apps.groups.models import Group, GroupTerms, Guarantor, Membership

admin.site.register([Group, Membership, Guarantor])
admin.site.register(GroupTerms, ReadOnlyModelAdmin)
