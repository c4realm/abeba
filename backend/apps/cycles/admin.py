from django.contrib import admin

from apps.cycles.models import Cycle, Dispute, Notice, Obligation

admin.site.register([Cycle, Obligation, Notice, Dispute])
