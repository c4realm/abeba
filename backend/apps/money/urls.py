from django.urls import path

from . import views, views_extra

urlpatterns = [
    path('obligations/<uuid:obligation_id>/pay/', views.PayObligation.as_view()),
    path('payments/<uuid:payment_id>/acknowledge/', views.AcknowledgePayment.as_view()),
    path('groups/<uuid:pk>/payments/', views.GroupPayments.as_view()),
    path('groups/<uuid:pk>/ledger/', views.GroupLedger.as_view()),
    path('cycles/<uuid:cycle_id>/close/', views.CloseCycle.as_view()),
    path('groups/<uuid:pk>/payouts/', views.GroupPayouts.as_view()),
    path('payouts/<uuid:payout_id>/acknowledge/', views.AcknowledgePayout.as_view()),
    path('payments/providers/', views_extra.PaymentProviderStatuses.as_view()),
    path('payments/webhooks/<str:provider>/', views_extra.PaymentWebhookReceiver.as_view()),
    path('me/commission/', views_extra.MyAnnualCommission.as_view()),
    path('admin/commissions/', views_extra.AdminAnnualCommissionList.as_view()),
]
