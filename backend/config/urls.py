from django.urls import include, path

urlpatterns = [
    path('api/v1/', include('apps.core.urls')),
    path('api/v1/auth/', include('apps.accounts.urls')),
    path('api/v1/groups/', include('apps.groups.urls')),
    path('api/v1/', include('apps.cycles.urls')),
    path('api/v1/', include('apps.money.urls')),
]
