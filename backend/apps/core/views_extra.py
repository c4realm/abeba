from rest_framework import serializers, status
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.permissions import AllowAny, BasePermission, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from apps.accounts.models import User
from apps.audit.models import ComplianceItem, IncidentCase
from apps.groups.models import MessageReport
from services import assistant, commission, ops
from services import messages as message_service
from services.rules import DEFAULT_RULES, RuleViolation


class IsOpsRole(BasePermission):
    ALLOWED = (
        User.Role.ADMIN,
        User.Role.COMPLIANCE,
        User.Role.SUPPORT,
        User.Role.FINANCE_REVIEWER,
        User.Role.SECURITY_ADMIN,
    )

    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated and request.user.role in self.ALLOWED)


class IsIncidentReviewer(BasePermission):
    ALLOWED = (User.Role.ADMIN, User.Role.COMPLIANCE, User.Role.SECURITY_ADMIN)

    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated and request.user.role in self.ALLOWED)


class IncidentCaseSerializer(serializers.ModelSerializer):
    class Meta:
        model = IncidentCase
        fields = [
            "id",
            "case_ref",
            "title",
            "category",
            "severity",
            "status",
            "summary",
            "group_id",
            "subject_user_id",
            "opened_by_id",
            "resolution_note",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "case_ref", "opened_by_id", "created_at", "updated_at"]


class IncidentCreateSerializer(serializers.Serializer):
    title = serializers.CharField(min_length=4, max_length=140, trim_whitespace=True)
    category = serializers.CharField(min_length=2, max_length=48, trim_whitespace=True)
    severity = serializers.ChoiceField(choices=IncidentCase.Severity.values, default=IncidentCase.Severity.MEDIUM)
    summary = serializers.CharField(min_length=10, max_length=2000, trim_whitespace=True)
    group_id = serializers.UUIDField(required=False, allow_null=True)
    subject_user_id = serializers.UUIDField(required=False, allow_null=True)


class ComplianceItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = ComplianceItem
        fields = [
            "id",
            "requirement",
            "source",
            "applicability",
            "owner",
            "status",
            "evidence",
            "review_date",
            "next_action",
            "updated_at",
        ]
        read_only_fields = ["id", "updated_at"]


class MessageReportAdminSerializer(serializers.ModelSerializer):
    message_body = serializers.CharField(source="message.body", read_only=True)
    group_id = serializers.UUIDField(source="message.group_id", read_only=True)
    group_name = serializers.CharField(source="message.group.name", read_only=True)

    class Meta:
        model = MessageReport
        fields = [
            "id",
            "group_id",
            "group_name",
            "message",
            "message_body",
            "reason",
            "status",
            "resolution_note",
            "reviewed_at",
            "created_at",
        ]
        read_only_fields = fields


class ReviewReportSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=[MessageReport.Status.REVIEWED, MessageReport.Status.DISMISSED])
    resolution_note = serializers.CharField(min_length=3, max_length=500, trim_whitespace=True)
    remove_message = serializers.BooleanField(required=False, default=False)


class AssistantChatSerializer(serializers.Serializer):
    prompt = serializers.CharField(min_length=1, max_length=1000, trim_whitespace=True)
    language = serializers.ChoiceField(choices=["en", "am"], required=False, default="en")


class PublicRules(APIView):
    """Publicly readable Equb Charter rules and transparent fee disclosure."""
    authentication_classes = []
    permission_classes = [AllowAny]

    def get(self, request):
        return Response({
            "charter": DEFAULT_RULES,
            "eligibility": {"min_age": 18, "verified_email_required": True},
            "platform_commission": {
                "annual_rate": str(commission.get_commission_rate()),
                "collection_enabled": commission.is_commission_collection_enabled(),
                "note": "Distinct from the Charter 2% early-recipient premium.",
            },
        })


class AssistantStatus(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response(assistant.assistant_status_summary())


class AssistantChat(APIView):
    permission_classes = [IsAuthenticated]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "auth"

    def post(self, request):
        s = AssistantChatSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        try:
            reply = assistant.ask_assistant(
                prompt=s.validated_data["prompt"],
                target_language=s.validated_data["language"],
            )
        except RuleViolation as err:
            raise ValidationError({"detail": err.message, "code": err.code}) from err
        return Response(reply)


class AdminPlatformOverview(APIView):
    permission_classes = [IsOpsRole]

    def get(self, request):
        return Response(ops.get_platform_overview())


class AdminIncidentListCreate(APIView):
    permission_classes = [IsIncidentReviewer]

    def get(self, request):
        rows = IncidentCase.objects.order_by("-created_at")[:100]
        return Response({"results": IncidentCaseSerializer(rows, many=True).data})

    def post(self, request):
        s = IncidentCreateSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        case = ops.open_incident_case(request.user, **s.validated_data)
        return Response(IncidentCaseSerializer(case).data, status=status.HTTP_201_CREATED)


class AdminIncidentExport(APIView):
    permission_classes = [IsIncidentReviewer]

    def post(self, request, incident_id):
        try:
            package = ops.build_evidence_package(request.user, incident_id)
        except RuleViolation as err:
            if err.code == "not_found":
                raise NotFound(err.message) from err
            raise ValidationError({"detail": err.message}) from err
        return Response(package)


class AdminComplianceList(APIView):
    permission_classes = [IsOpsRole]

    def get(self, request):
        ops.ensure_default_compliance_items()
        rows = ComplianceItem.objects.order_by("status", "requirement")
        return Response({"results": ComplianceItemSerializer(rows, many=True).data})


class AdminMessageReportList(APIView):
    permission_classes = [IsOpsRole]

    def get(self, request):
        rows = MessageReport.objects.select_related("message__group").order_by("-created_at")[:100]
        return Response({"results": MessageReportAdminSerializer(rows, many=True).data})


class AdminReviewMessageReport(APIView):
    permission_classes = [IsIncidentReviewer]

    def post(self, request, report_id):
        s = ReviewReportSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        try:
            report = message_service.review_report(
                request.user,
                report_id=report_id,
                status=s.validated_data["status"],
                resolution_note=s.validated_data["resolution_note"],
                remove_message=s.validated_data["remove_message"],
            )
        except RuleViolation as err:
            if err.code == "not_found":
                raise NotFound(err.message) from err
            raise ValidationError({"detail": err.message}) from err
        return Response({"id": str(report.id), "status": report.status})
