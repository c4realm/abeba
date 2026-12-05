from django.urls import path

from . import views

urlpatterns = [
    path('notices/', views.MyNotices.as_view()),
    path('notices/<uuid:notice_id>/read/', views.MarkNoticeRead.as_view()),
    path('obligations/<uuid:obligation_id>/disputes/', views.OpenDispute.as_view()),
    path('obligations/<uuid:obligation_id>/extend/', views.GrantHardshipExtension.as_view()),
    path('groups/<uuid:pk>/disputes/', views.GroupDisputes.as_view()),
]
