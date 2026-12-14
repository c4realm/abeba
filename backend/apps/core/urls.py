from django.urls import path

from . import views

urlpatterns = [
    path('health/', views.health),
    path('internal/run-deadlines/', views.RunDeadlines.as_view()),
    path('admin/disputes/', views.AdminDisputeList.as_view()),
    path('admin/disputes/<uuid:dispute_id>/resolve/', views.AdminResolveDispute.as_view()),
    path('admin/groups/', views.AdminGroupList.as_view()),
    path('admin/groups/<uuid:group_id>/dissolve/', views.AdminDissolveGroup.as_view()),
    path('admin/users/', views.AdminUserList.as_view()),
    path('admin/users/<uuid:user_id>/standing/', views.AdminSetStanding.as_view()),
    path('admin/security-events/', views.AdminSecurityEventList.as_view()),
    path('admin/student-registry/', views.AdminStudentRegistryListCreate.as_view()),
    path('admin/audit/verify/', views.AdminAuditVerify.as_view()),
]
