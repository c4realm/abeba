from django.contrib import admin

from apps.core.admin import ReadOnlyModelAdmin
from apps.money.models import LedgerEntry, Payment, Payout, ShortfallCover

admin.site.register([LedgerEntry, Payment, Payout, ShortfallCover], ReadOnlyModelAdmin)
