from django.urls import path

from . import views

urlpatterns = [
    path('register/', views.Register.as_view()),
    path('login/', views.Login.as_view()),
    path('refresh/', views.Refresh.as_view()),
    path('logout/', views.Logout.as_view()),
    path('me/', views.Profile.as_view()),
    path('verify-email/request/', views.VerifyEmailRequest.as_view()),
    path('verify-email/confirm/', views.VerifyEmailConfirm.as_view()),
    path('password-reset/request/', views.PasswordResetRequest.as_view()),
    path('password-reset/confirm/', views.PasswordResetConfirm.as_view()),
    path('fayda/status/', views.FaydaStatus.as_view()),
    path('fayda/start/', views.FaydaStart.as_view()),
    path('fayda/callback/', views.FaydaCallback.as_view()),
    path('fayda/simulate/', views.FaydaSimulate.as_view()),
]
