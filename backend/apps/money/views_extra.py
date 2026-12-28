from rest_framework import serializers, status
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from apps.accounts.models import User
from apps.money.models import AnnualCommission
from services import commission, providers
from services.rules import RuleViolation


class IsFinanceOrAdmin(IsAuthenticated):
    def has_permission(self, request, view):
        return bool(
            super().has_permission(request, view)
            and request.user.role in (User.Role.ADMIN, User.Role.FINANCE_REVIEWER)
        )


class AnnualCommissionSerializer(serializers.ModelSerializer):
    user_phone = serializers.CharField(source="user.phone", read_only=True)
    user_name = serializers.CharField(source="user.full_name", read_only=True)

    class Meta:
        model = AnnualCommission
        fields = [
            "id",
            "user",
            "user_phone",
            "user_name",
            "period_start",
            "period_end",
            "eligible_volume",
            "rate",
            "commission_amount",
            "status",
            "receipt_no",
            "created_at",
        ]
        read_only_fields = fields


class PaymentProviderStatuses(APIView):
    """Configuration status for Telebirr, CBE Birr, and eBirr (never exposes secrets)."""
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response({"providers": providers.list_provider_statuses()})


class PaymentWebhookReceiver(APIView):
    """Verified provider callback receiver with HMAC signature check, replay protection, and atomic booking."""
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "pay"

    def post(self, request, provider: str):
        try:
            adapter = providers.get_adapter(provider)
            verified = adapter.verify_webhook(raw_body=request.body, headers=request.headers)
            payment, processed = providers.process_verified_provider_event(verified)
        except RuleViolation as err:
            if err.code == "invalid_signature":
                raise PermissionDenied(err.message) from err
            if err.code == "not_found":
                raise NotFound(err.message) from err
            raise ValidationError({"detail": err.message, "code": err.code}) from err

        return Response(
            {
                "processed": processed,
                "reference": payment.reference if payment else verified.reference,
                "normalized_state": payment.normalized_state if payment else verified.normalized_state,
            },
            status=status.HTTP_200_OK,
        )


class MyAnnualCommission(APIView):
    """Member-facing annual 2% platform commission estimate & history (separate from early premium)."""
    permission_classes = [IsAuthenticated]

    def get(self, request):
        estimate = commission.estimate_member_commission(request.user)
        history = AnnualCommission.objects.filter(user=request.user).order_by("-period_end")[:12]
        return Response({
            "estimate": estimate,
            "history": AnnualCommissionSerializer(history, many=True).data,
        })


class AdminAnnualCommissionList(APIView):
    """Finance/Admin reporting view for annual 2% platform commissions."""
    permission_classes = [IsFinanceOrAdmin]

    def get(self, request):
        rows = AnnualCommission.objects.select_related("user").order_by("-period_end")[:100]
        return Response({
            "rate": str(commission.get_commission_rate()),
            "collection_enabled": commission.is_commission_collection_enabled(),
            "results": AnnualCommissionSerializer(rows, many=True).data,
        })
