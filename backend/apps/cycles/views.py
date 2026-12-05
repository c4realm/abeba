from django.shortcuts import get_object_or_404
from rest_framework import generics, status
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.groups.models import Group, Membership
from services import cycles as cycle_service
from services.rules import RuleViolation

from .models import Dispute, Notice
from .serializers import (
    DisputeSerializer,
    HardshipExtensionSerializer,
    NoticeSerializer,
    OpenDisputeSerializer,
)

CONFIRMED_MEMBERSHIP = [Membership.Status.APPROVED, Membership.Status.ACTIVE]


def _raise_for_violation(err: RuleViolation):
    if err.code in ("restricted", "forbidden"):
        raise PermissionDenied(err.message) from err
    if err.code == "not_found":
        raise NotFound(err.message) from err
    raise ValidationError({"detail": err.message}) from err


class MyNotices(generics.ListAPIView):
    serializer_class = NoticeSerializer

    def get_queryset(self):
        return Notice.objects.filter(user=self.request.user).order_by("-created_at")


class MarkNoticeRead(APIView):
    def post(self, request, notice_id):
        try:
            notice = cycle_service.mark_notice_read(request.user, notice_id)
        except RuleViolation as err:
            _raise_for_violation(err)
        return Response(NoticeSerializer(notice).data)


class OpenDispute(APIView):
    def post(self, request, obligation_id):
        incoming = OpenDisputeSerializer(data=request.data)
        incoming.is_valid(raise_exception=True)
        try:
            dispute = cycle_service.open_dispute(
                request.user, obligation_id, reason=incoming.validated_data["reason"]
            )
        except RuleViolation as err:
            _raise_for_violation(err)
        return Response(DisputeSerializer(dispute).data, status=status.HTTP_201_CREATED)


class GroupDisputes(generics.ListAPIView):
    serializer_class = DisputeSerializer

    def get_queryset(self):
        group = get_object_or_404(
            Group.objects.filter(memberships__user=self.request.user, memberships__status__in=CONFIRMED_MEMBERSHIP),
            pk=self.kwargs["pk"],
        )
        qs = Dispute.objects.filter(group=group)
        if group.organizer_id != self.request.user.id:
            qs = qs.filter(opened_by=self.request.user)
        return qs.order_by("-created_at")


class GrantHardshipExtension(APIView):
    def post(self, request, obligation_id):
        incoming = HardshipExtensionSerializer(data=request.data)
        incoming.is_valid(raise_exception=True)
        try:
            ob = cycle_service.grant_hardship_extension(
                request.user, obligation_id, days=incoming.validated_data["days"]
            )
        except RuleViolation as err:
            _raise_for_violation(err)
        return Response({"id": str(ob.id), "extension_days": ob.extension_days})
