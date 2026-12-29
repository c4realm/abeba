from rest_framework import serializers, status
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.permissions import AllowAny, BasePermission, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from apps.accounts.models import User
from apps.audit.models import ComplianceItem, ContactMessage, IncidentCase
from apps.groups.models import DirectMessage, MessageReport
from services import assistant, commission, direct_chat, ops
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
    language = serializers.ChoiceField(
        choices=["am", "en", "om", "ti", "so", "sid", "wal"], required=False, default="am"
    )
    history = serializers.ListField(child=serializers.DictField(), required=False, default=list)


class AssistantTtsSerializer(serializers.Serializer):
    text = serializers.CharField(min_length=1, max_length=800, trim_whitespace=True)
    language = serializers.ChoiceField(
        choices=["am", "en", "om", "ti", "so", "sid", "wal"], required=False, default="am"
    )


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
                conversation_history=s.validated_data.get("history", []),
            )
        except RuleViolation as err:
            raise ValidationError({"detail": err.message, "code": err.code}) from err
        return Response(reply)


class AssistantTts(APIView):
    permission_classes = [IsAuthenticated]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "auth"

    def post(self, request):
        s = AssistantTtsSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        try:
            result = assistant.synthesize_speech(
                text=s.validated_data["text"],
                target_language=s.validated_data["language"],
            )
        except RuleViolation as err:
            raise ValidationError({"detail": err.message, "code": err.code}) from err
        return Response(result)


class AssistantStt(APIView):
    permission_classes = [IsAuthenticated]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "auth"

    def post(self, request):
        upload = request.FILES.get("audio")
        if not upload:
            raise ValidationError({"detail": "Please attach an audio recording."})
        language = str(request.data.get("language", "am"))
        try:
            result = assistant.transcribe_speech(
                audio_bytes=upload.read(),
                filename=upload.name or "audio.webm",
                language=language,
            )
        except RuleViolation as err:
            raise ValidationError({"detail": err.message, "code": err.code}) from err
        return Response(result)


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


class DirectMessageSerializer(serializers.ModelSerializer):
    sender_id = serializers.UUIDField(source="sender.id", read_only=True)
    sender_name = serializers.CharField(source="sender.full_name", read_only=True)
    recipient_id = serializers.UUIDField(source="recipient.id", read_only=True)

    class Meta:
        model = DirectMessage
        fields = ["id", "sender_id", "sender_name", "recipient_id", "body", "read_at", "created_at"]
        read_only_fields = fields


class DirectMessageCreateSerializer(serializers.Serializer):
    body = serializers.CharField(min_length=1, max_length=2000, trim_whitespace=True)


class ChatUnreadSummary(APIView):
    """Aggregate unread notification counts across private DMs and group chats."""
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response(direct_chat.get_unread_summary(request.user))


class ChatContactList(APIView):
    """Members sharing an Equb circle with the current user (plus existing DM threads)."""
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response({"results": direct_chat.list_contacts(request.user)})


class DirectMessageThread(APIView):
    """Private 1-on-1 message thread between authorized Equb peers."""
    permission_classes = [IsAuthenticated]

    def get(self, request, peer_id):
        try:
            msgs = direct_chat.list_thread_and_mark_read(request.user, peer_id)
        except RuleViolation as err:
            from rest_framework.exceptions import PermissionDenied

            raise PermissionDenied(err.message) from err
        return Response({"results": DirectMessageSerializer(msgs, many=True).data})

    def post(self, request, peer_id):
        s = DirectMessageCreateSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        try:
            msg = direct_chat.send_direct_message(request.user, peer_id, body=s.validated_data["body"])
        except RuleViolation as err:
            if err.code == "forbidden":
                from rest_framework.exceptions import PermissionDenied

                raise PermissionDenied(err.message) from err
            raise ValidationError({"detail": err.message}) from err
        return Response(DirectMessageSerializer(msg).data, status=status.HTTP_201_CREATED)


class ContactMessageSerializer(serializers.ModelSerializer):
    class Meta:
        model = ContactMessage
        fields = ["id", "name", "phone", "email", "category", "message", "created_at"]
        read_only_fields = ["id", "created_at"]


class PublicContactSubmit(APIView):
    """Public contact & complaint submission endpoint (throttled)."""
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "auth"

    def post(self, request):
        s = ContactMessageSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        record = ContactMessage.objects.create(**s.validated_data)
        return Response(
            {"id": str(record.id), "category": record.category, "detail": "Thank you! Our team received your message."},
            status=status.HTTP_201_CREATED,
        )


class AdminContactList(APIView):
    permission_classes = [IsOpsRole]

    def get(self, request):
        rows = ContactMessage.objects.order_by("-created_at")[:100]
        return Response({"results": ContactMessageSerializer(rows, many=True).data})
