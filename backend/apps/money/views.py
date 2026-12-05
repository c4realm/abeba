from django.shortcuts import get_object_or_404
from rest_framework import generics, status
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from apps.groups.models import Group, Membership
from services import groups as group_service
from services import ledger as ledger_service
from services import payments as payment_service
from services import payout as payout_service

from .models import LedgerEntry, Payment, Payout
from .serializers import (
    AcknowledgePaymentSerializer,
    LedgerEntrySerializer,
    PaymentSerializer,
    PayObligationSerializer,
    PayoutSerializer,
)

CONFIRMED_MEMBERSHIP = [Membership.Status.APPROVED, Membership.Status.ACTIVE]


def _raise_for_violation(err: group_service.RuleViolation):
    if err.code in ("restricted", "forbidden"):
        raise PermissionDenied(err.message) from err
    if err.code == "not_found":
        raise NotFound(err.message) from err
    raise ValidationError({"detail": err.message}) from err


class PayObligation(APIView):
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "pay"

    def post(self, request, obligation_id):
        incoming = PayObligationSerializer(data=request.data)
        incoming.is_valid(raise_exception=True)
        key = request.headers.get("Idempotency-Key") or incoming.validated_data.get("idempotency_key", "")
        try:
            payment, created = payment_service.pay_obligation(
                request.user,
                obligation_id,
                method=incoming.validated_data["method"],
                idempotency_key=key,
                simulate_failure=incoming.validated_data["simulate_failure"],
            )
        except group_service.RuleViolation as err:
            _raise_for_violation(err)
        code = status.HTTP_201_CREATED if created else status.HTTP_200_OK
        return Response(PaymentSerializer(payment).data, status=code)


class AcknowledgePayment(APIView):
    def post(self, request, payment_id):
        incoming = AcknowledgePaymentSerializer(data=request.data)
        incoming.is_valid(raise_exception=True)
        try:
            payment = payment_service.acknowledge_cash_payment(
                request.user, payment_id, approve=incoming.validated_data["approve"]
            )
        except group_service.RuleViolation as err:
            _raise_for_violation(err)
        return Response(PaymentSerializer(payment).data)


class GroupPayments(generics.ListAPIView):
    serializer_class = PaymentSerializer

    def get_queryset(self):
        group = get_object_or_404(
            Group.objects.filter(memberships__user=self.request.user, memberships__status__in=CONFIRMED_MEMBERSHIP),
            pk=self.kwargs["pk"],
        )
        qs = Payment.objects.filter(group=group).select_related("membership__user")
        if group.organizer_id != self.request.user.id:
            qs = qs.filter(membership__user=self.request.user)
        return qs.order_by("-created_at")


class GroupLedger(APIView):
    def get(self, request, pk):
        group = get_object_or_404(
            Group.objects.filter(memberships__user=request.user, memberships__status__in=CONFIRMED_MEMBERSHIP),
            pk=pk,
        )
        membership = Membership.objects.filter(group=group, user=request.user, status__in=CONFIRMED_MEMBERSHIP).first()
        summary = ledger_service.group_ledger_summary(group, membership=membership)
        entries_qs = LedgerEntry.objects.filter(group=group)
        if group.organizer_id != request.user.id:
            entries_qs = entries_qs.filter(membership=membership)
        entries = LedgerEntrySerializer(entries_qs.order_by("created_at", "id"), many=True).data
        return Response({"summary": summary, "entries": entries})


class CloseCycle(APIView):
    def post(self, request, cycle_id):
        try:
            payout = payout_service.close_cycle(cycle_id, actor=request.user)
        except group_service.RuleViolation as err:
            _raise_for_violation(err)
        return Response(PayoutSerializer(payout).data)


class GroupPayouts(generics.ListAPIView):
    serializer_class = PayoutSerializer

    def get_queryset(self):
        group = get_object_or_404(
            Group.objects.filter(memberships__user=self.request.user, memberships__status__in=CONFIRMED_MEMBERSHIP),
            pk=self.kwargs["pk"],
        )
        return Payout.objects.filter(cycle__group=group).select_related("cycle", "recipient__user").order_by(
            "cycle__number"
        )


class AcknowledgePayout(APIView):
    def post(self, request, payout_id):
        try:
            payout = payout_service.acknowledge_payout(request.user, payout_id)
        except group_service.RuleViolation as err:
            _raise_for_violation(err)
        return Response(PayoutSerializer(payout).data)
