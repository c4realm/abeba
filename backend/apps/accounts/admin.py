from django.contrib import admin

from apps.accounts.models import AuthToken, StudentRegistry, User

admin.site.register([User, AuthToken, StudentRegistry])
