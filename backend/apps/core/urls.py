from django.urls import path

from . import views, views_extra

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
    path('public/rules/', views_extra.PublicRules.as_view()),
    path('public/contact/', views_extra.PublicContactSubmit.as_view()),
    path('admin/contacts/', views_extra.AdminContactList.as_view()),
    path('assistant/status/', views_extra.AssistantStatus.as_view()),
    path('assistant/chat/', views_extra.AssistantChat.as_view()),
    path('assistant/tts/', views_extra.AssistantTts.as_view()),
    path('assistant/stt/', views_extra.AssistantStt.as_view()),
    path('chats/unread/', views_extra.ChatUnreadSummary.as_view()),
    path('chats/contacts/', views_extra.ChatContactList.as_view()),
    path('chats/direct/<uuid:peer_id>/', views_extra.DirectMessageThread.as_view()),
    path('admin/overview/', views_extra.AdminPlatformOverview.as_view()),
    path('admin/incidents/', views_extra.AdminIncidentListCreate.as_view()),
    path('admin/incidents/<uuid:incident_id>/export/', views_extra.AdminIncidentExport.as_view()),
    path('admin/compliance/', views_extra.AdminComplianceList.as_view()),
    path('admin/message-reports/', views_extra.AdminMessageReportList.as_view()),
    path('admin/message-reports/<uuid:report_id>/review/', views_extra.AdminReviewMessageReport.as_view()),
]
