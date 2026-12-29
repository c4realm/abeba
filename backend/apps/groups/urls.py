from django.urls import path

from . import views, views_extra

urlpatterns = [
    path('', views.GroupListCreate.as_view()),
    path('join/', views.JoinGroup.as_view()),
    path('<uuid:pk>/', views.GroupDetail.as_view()),
    path('<uuid:pk>/open-recruiting/', views.OpenRecruiting.as_view()),
    path('<uuid:pk>/members/', views.GroupMembers.as_view()),
    path('<uuid:pk>/members/<uuid:membership_id>/approve/', views.ApproveMember.as_view()),
    path('<uuid:pk>/members/<uuid:membership_id>/remove/', views.RemoveMember.as_view()),
    path('<uuid:pk>/terms/', views.GroupTermsDetail.as_view()),
    path('<uuid:pk>/accept-terms/', views.AcceptTerms.as_view()),
    path('<uuid:pk>/lock/', views.LockGroup.as_view()),
    path('<uuid:pk>/start/', views.StartGroup.as_view()),
    path('<uuid:pk>/cycles/', views.GroupCycles.as_view()),
    path('<uuid:pk>/obligations/', views.GroupObligations.as_view()),
    path('<uuid:pk>/guarantors/', views.GroupGuarantors.as_view()),
    path('guarantors/<uuid:guarantor_id>/respond/', views.RespondGuarantor.as_view()),
    path('<uuid:pk>/lottery-verify/', views_extra.GroupLotteryVerify.as_view()),
    path('<uuid:pk>/messages/', views_extra.GroupMessageListCreate.as_view()),
    path('<uuid:pk>/messages/read/', views_extra.GroupMessageMarkRead.as_view()),
    path('<uuid:pk>/messages/<uuid:message_id>/report/', views_extra.GroupMessageReport.as_view()),
]
