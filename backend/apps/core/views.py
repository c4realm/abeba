import hmac
import re

from django.conf import settings
from django.http import JsonResponse
from django.urls import URLPattern, URLResolver, get_resolver
from rest_framework import generics, serializers
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError
from rest_framework.permissions import AllowAny, BasePermission
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import StudentRegistry, User
from apps.accounts.serializers import ProfileSerializer
from apps.audit.models import SecurityEvent
from apps.cycles.models import Dispute
from apps.cycles.serializers import DisputeSerializer, ResolveDisputeSerializer
from apps.groups.models import Group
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


class AdminGroupSerializer(serializers.ModelSerializer):
    organizer_phone = serializers.CharField(source="organizer.phone", read_only=True)
    organizer_name = serializers.CharField(source="organizer.full_name", read_only=True)

    class Meta:
        model = Group
        fields = [
            "id", "name", "organizer", "organizer_phone", "organizer_name", "member_count",
            "contribution", "frequency", "payout_model", "lottery_seed", "status",
            "student_only", "start_date", "created_at",
        ]
        read_only_fields = fields


class SecurityEventSerializer(serializers.ModelSerializer):
    class Meta:
        model = SecurityEvent
        fields = ["id", "event_type", "actor_id", "ip_address", "detail", "created_at"]
        read_only_fields = fields


class StudentRegistrySerializer(serializers.ModelSerializer):
    class Meta:
        model = StudentRegistry
        fields = ["id", "student_id", "full_name", "institution", "enrolled_until"]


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


class AdminDisputeList(generics.ListAPIView):
    permission_classes = [IsAdminRole]
    serializer_class = DisputeSerializer

    def get_queryset(self):
        qs = Dispute.objects.all().order_by("-created_at")
        status_filter = self.request.query_params.get("status")
        if status_filter:
            qs = qs.filter(status=status_filter)
        return qs


class AdminGroupList(generics.ListAPIView):
    permission_classes = [IsAdminRole]
    serializer_class = AdminGroupSerializer

    def get_queryset(self):
        qs = Group.objects.select_related("organizer").order_by("-created_at")
        status_filter = self.request.query_params.get("status")
        if status_filter:
            qs = qs.filter(status=status_filter)
        return qs


class AdminUserList(generics.ListAPIView):
    permission_classes = [IsAdminRole]
    serializer_class = ProfileSerializer

    def get_queryset(self):
        qs = User.objects.all().order_by("-created_at")
        standing = self.request.query_params.get("standing")
        role = self.request.query_params.get("role")
        if standing:
            qs = qs.filter(standing=standing)
        if role:
            qs = qs.filter(role=role)
        return qs


class AdminSecurityEventList(generics.ListAPIView):
    permission_classes = [IsAdminRole]
    serializer_class = SecurityEventSerializer

    def get_queryset(self):
        qs = SecurityEvent.objects.all().order_by("-created_at")
        event_type = self.request.query_params.get("event_type")
        if event_type:
            qs = qs.filter(event_type=event_type)
        return qs


class AdminStudentRegistryListCreate(generics.ListCreateAPIView):
    permission_classes = [IsAdminRole]
    serializer_class = StudentRegistrySerializer

    def get_queryset(self):
        qs = StudentRegistry.objects.all().order_by("student_id")
        student_id = self.request.query_params.get("student_id")
        if student_id:
            qs = qs.filter(student_id__icontains=student_id)
        return qs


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
        expected_head = request.query_params.get("expected_head")
        anchor_match = audit.matches_anchor(expected_head) if expected_head else None
        return Response({
            "ok": ok and (anchor_match is not False),
            "chain_ok": ok,
            "anchor_match": anchor_match,
            "first_bad_seq": first_bad_seq,
            "count": count,
            "head_hash": audit.head_hash(),
        })


_PATH_PARAM_RE = re.compile(r"<(?:(?P<conv>[^:>]+):)?(?P<name>[^>]+)>")


def _iter_api_routes(patterns, prefix: str = ""):
    for entry in patterns:
        if isinstance(entry, URLResolver):
            yield from _iter_api_routes(entry.url_patterns, prefix + str(entry.pattern))
        elif isinstance(entry, URLPattern):
            yield prefix + str(entry.pattern), entry.callback


class OpenAPISchema(APIView):
    """Lightweight OpenAPI 3.0.3 JSON schema generated directly from Django/DRF routes."""
    authentication_classes = []
    permission_classes = [AllowAny]

    def get(self, request):
        paths = {}
        for raw_route, callback in _iter_api_routes(get_resolver().url_patterns):
            if not raw_route.startswith("api/v1/") or raw_route == "api/v1/schema/":
                continue
            params = []

            def _sub(match, _params=params):
                conv, name = match.group("conv"), match.group("name")
                schema = {"type": "string", "format": "uuid"} if conv == "uuid" else {"type": "string"}
                _params.append({"name": name, "in": "path", "required": True, "schema": schema})
                return "{" + name + "}"

            openapi_path = "/" + _PATH_PARAM_RE.sub(_sub, raw_route)
            view_cls = getattr(callback, "view_class", None)
            if view_cls is not None:
                methods = [m for m in view_cls.http_method_names if m != "options" and hasattr(view_cls, m)]
                is_public = AllowAny in getattr(view_cls, "permission_classes", [])
                summary = (view_cls.__doc__ or view_cls.__name__).strip().splitlines()[0]
            else:
                methods = ["get"]
                is_public = True
                summary = callback.__name__

            ops = {}
            for method in methods:
                op = {"summary": summary, "responses": {"200": {"description": "OK"}}}
                if params:
                    op["parameters"] = list(params)
                if not is_public:
                    op["security"] = [{"bearerAuth": []}]
                ops[method] = op
            if ops:
                paths[openapi_path] = ops

        return Response({
            "openapi": "3.0.3",
            "info": {
                "title": "Abeba Equb API",
                "version": "1.0.0",
                "description": "Digital Ethiopian Equb platform REST API (academic sandbox).",
            },
            "components": {
                "securitySchemes": {
                    "bearerAuth": {"type": "http", "scheme": "bearer", "bearerFormat": "JWT"}
                }
            },
            "paths": dict(sorted(paths.items())),
        })
