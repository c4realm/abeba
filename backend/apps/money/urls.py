from django.urls import path

from . import views

urlpatterns = [
    path('obligations/<uuid:obligation_id>/pay/', views.PayObligation.as_view()),
    path('payments/<uuid:payment_id>/acknowledge/', views.AcknowledgePayment.as_view()),
    path('groups/<uuid:pk>/payments/', views.GroupPayments.as_view()),
    path('groups/<uuid:pk>/ledger/', views.GroupLedger.as_view()),
    path('cycles/<uuid:cycle_id>/close/', views.CloseCycle.as_view()),
    path('groups/<uuid:pk>/payouts/', views.GroupPayouts.as_view()),
    path('payouts/<uuid:payout_id>/acknowledge/', views.AcknowledgePayout.as_view()),
]
