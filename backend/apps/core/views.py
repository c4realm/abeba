import hmac

from django.conf import settings
from django.http import JsonResponse
from rest_framework import serializers
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError
from rest_framework.permissions import AllowAny, BasePermission
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import User
from apps.cycles.serializers import DisputeSerializer, ResolveDisputeSerializer
from services import audit
from services import cycles as cycle_service
from services.deadlines import process_deadlines
from services.rules import RuleViolation


class IsAdminRole(BasePermission):
    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated and request.user.role == User.Role.ADMIN)


class AdminStandingSerializer(serializers.Serializer):
    standing = serializers.ChoiceField(choices=User.Standing.values)
    reason = serializers.CharField(min_length=3, max_length=500, trim_whitespace=True)


class AdminDissolveSerializer(serializers.Serializer):
    reason = serializers.CharField(min_length=3, max_length=500, trim_whitespace=True)


def _raise_for_violation(err: RuleViolation):
    if err.code in ("restricted", "forbidden"):
        raise PermissionDenied(err.message) from err
    if err.code == "not_found":
        raise NotFound(err.message) from err
    raise ValidationError({"detail": err.message}) from err


def health(request):
    return JsonResponse({"status": "ok"})


class RunDeadlines(APIView):
    """Hourly job entrypoint (GitHub Actions). Idempotent. POST only, token protected (T9)."""
    authentication_classes = []
    permission_classes = [AllowAny]

    def post(self, request):
        token = request.headers.get("X-Cron-Token", "")
        expected = settings.CRON_TOKEN
        if not expected or not hmac.compare_digest(token.encode(), expected.encode()):
            return JsonResponse({"detail": "unauthorized"}, status=401)
        return JsonResponse(process_deadlines())


class AdminResolveDispute(APIView):
    permission_classes = [IsAdminRole]

    def post(self, request, dispute_id):
        incoming = ResolveDisputeSerializer(data=request.data)
        incoming.is_valid(raise_exception=True)
        try:
            dispute = cycle_service.resolve_dispute(
                request.user,
                dispute_id,
                outcome=incoming.validated_data["outcome"],
                resolution_note=incoming.validated_data["reason"],
            )
        except RuleViolation as err:
            _raise_for_violation(err)
        return Response(DisputeSerializer(dispute).data)


class AdminSetStanding(APIView):
    permission_classes = [IsAdminRole]

    def post(self, request, user_id):
        incoming = AdminStandingSerializer(data=request.data)
        incoming.is_valid(raise_exception=True)
        try:
            user = cycle_service.admin_set_standing(
                request.user,
                user_id,
                standing=incoming.validated_data["standing"],
                reason=incoming.validated_data["reason"],
                ip_address=request.META.get("REMOTE_ADDR"),
            )
        except RuleViolation as err:
            _raise_for_violation(err)
        return Response({"id": str(user.id), "standing": user.standing})


class AdminDissolveGroup(APIView):
    permission_classes = [IsAdminRole]

    def post(self, request, group_id):
        incoming = AdminDissolveSerializer(data=request.data)
        incoming.is_valid(raise_exception=True)
        try:
            group = cycle_service.admin_dissolve_group(
                request.user,
                group_id,
                reason=incoming.validated_data["reason"],
                ip_address=request.META.get("REMOTE_ADDR"),
            )
        except RuleViolation as err:
            _raise_for_violation(err)
        return Response({"id": str(group.id), "status": group.status})


class AdminAuditVerify(APIView):
    permission_classes = [IsAdminRole]

    def get(self, request):
        ok, first_bad_seq, count = audit.verify_chain()
        return Response({
            "ok": ok,
            "first_bad_seq": first_bad_seq,
            "count": count,
            "head_hash": audit.head_hash(),
        })
