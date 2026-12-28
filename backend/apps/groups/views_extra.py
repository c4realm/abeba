from django.shortcuts import get_object_or_404
from rest_framework import serializers, status
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.groups.models import Group, GroupMessage
from apps.groups.views import groups_visible_to
from services import groups as group_service
from services import messages as message_service
from services.rules import RuleViolation


class GroupMessageSerializer(serializers.ModelSerializer):
    sender_name = serializers.CharField(source="sender.full_name", read_only=True)
    sender_id = serializers.UUIDField(source="sender.id", read_only=True)

    class Meta:
        model = GroupMessage
        fields = ["id", "group", "sender_id", "sender_name", "body", "is_announcement", "created_at"]
        read_only_fields = fields


class GroupMessageCreateSerializer(serializers.Serializer):
    body = serializers.CharField(min_length=1, max_length=2000, trim_whitespace=True)
    is_announcement = serializers.BooleanField(required=False, default=False)


class MessageReportCreateSerializer(serializers.Serializer):
    reason = serializers.CharField(min_length=5, max_length=500, trim_whitespace=True)


def _handle_violation(err: RuleViolation):
    if err.code == "forbidden":
        raise PermissionDenied(err.message) from err
    if err.code == "not_found":
        raise NotFound(err.message) from err
    raise ValidationError({"detail": err.message}) from err


class GroupLotteryVerify(APIView):
    """Independently verify a lottery group's slot draw against its seed and audit record."""
    permission_classes = [IsAuthenticated]

    def get(self, request, pk):
        group = get_object_or_404(groups_visible_to(request.user), pk=pk)
        return Response(group_service.verify_lottery_draw(group))


class GroupMessageListCreate(APIView):
    """Private group message thread and organizer announcements."""
    permission_classes = [IsAuthenticated]

    def get(self, request, pk):
        group = get_object_or_404(Group, pk=pk)
        try:
            qs = message_service.list_messages(group, request.user)
        except RuleViolation as err:
            _handle_violation(err)
        return Response(GroupMessageSerializer(qs[:100], many=True).data)

    def post(self, request, pk):
        group = get_object_or_404(Group, pk=pk)
        incoming = GroupMessageCreateSerializer(data=request.data)
        incoming.is_valid(raise_exception=True)
        try:
            msg = message_service.post_message(
                group,
                request.user,
                body=incoming.validated_data["body"],
                is_announcement=incoming.validated_data["is_announcement"],
            )
        except RuleViolation as err:
            _handle_violation(err)
        return Response(GroupMessageSerializer(msg).data, status=status.HTTP_201_CREATED)


class GroupMessageReport(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk, message_id):
        group = get_object_or_404(Group, pk=pk)
        incoming = MessageReportCreateSerializer(data=request.data)
        incoming.is_valid(raise_exception=True)
        try:
            report = message_service.report_message(
                group,
                request.user,
                message_id=message_id,
                reason=incoming.validated_data["reason"],
            )
        except RuleViolation as err:
            _handle_violation(err)
        return Response(
            {"id": str(report.id), "status": report.status},
            status=status.HTTP_201_CREATED,
        )


class GroupMessageMarkRead(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        from services import direct_chat

        group = get_object_or_404(Group, pk=pk)
        try:
            message_service._require_group_participant(group, request.user)
        except RuleViolation as err:
            _handle_violation(err)
        direct_chat.mark_group_messages_read(request.user, group)
        return Response({"ok": True})
