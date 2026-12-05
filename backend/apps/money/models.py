import uuid

from django.conf import settings
from django.db import models

from apps.core.models import AppendOnlyModel


class LedgerEntry(AppendOnlyModel):
    """Insert-only. Positive = charged to / contributed by the member, negative = paid out.
    Balances are always computed from these rows, never stored."""
    class Kind(models.TextChoices):
        CONTRIBUTION = "contribution"
        FEE = "fee"
        HOLDBACK = "holdback"
        RELEASE = "release"
        PREMIUM = "premium"
        BONUS = "bonus"
        PAYOUT = "payout"
        SETOFF = "setoff"
        COVER = "cover"
        REFUND = "refund"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    group = models.ForeignKey("groups.Group", on_delete=models.PROTECT)
    cycle = models.ForeignKey("cycles.Cycle", null=True, blank=True, on_delete=models.PROTECT)
    membership = models.ForeignKey("groups.Membership", null=True, blank=True, on_delete=models.PROTECT)
    kind = models.CharField(max_length=14, choices=Kind.choices)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    idempotency_key = models.CharField(max_length=120, unique=True, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [models.Index(fields=["group", "created_at"])]


class Payout(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending"
        PAID = "paid"
        ACKNOWLEDGED = "acknowledged"
        AUTO_ACKNOWLEDGED = "auto_acknowledged"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    cycle = models.OneToOneField("cycles.Cycle", on_delete=models.PROTECT)
    recipient = models.ForeignKey("groups.Membership", on_delete=models.PROTECT)
    gross = models.DecimalField(max_digits=12, decimal_places=2)
    premium = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    holdback = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    setoff = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    net = models.DecimalField(max_digits=12, decimal_places=2)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING)
    receipt_no = models.CharField(max_length=24, blank=True)
    paid_at = models.DateTimeField(null=True, blank=True)
    acknowledged_at = models.DateTimeField(null=True, blank=True)


class Payment(models.Model):
    class Method(models.TextChoices):
        SANDBOX = "sandbox"
        CASH = "cash"

    class Status(models.TextChoices):
        PENDING_ACK = "pending_ack"
        CONFIRMED = "confirmed"
        REJECTED = "rejected"
        FAILED = "failed"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    group = models.ForeignKey("groups.Group", on_delete=models.PROTECT, related_name="payments")
    obligation = models.ForeignKey("cycles.Obligation", on_delete=models.PROTECT, related_name="payments")
    membership = models.ForeignKey("groups.Membership", on_delete=models.PROTECT, related_name="payments")
    method = models.CharField(max_length=12, choices=Method.choices)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    status = models.CharField(max_length=16, choices=Status.choices)
    idempotency_key = models.CharField(max_length=120, unique=True)
    reference = models.CharField(max_length=64, blank=True)
    ack_deadline_at = models.DateTimeField(null=True, blank=True)
    confirmed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="confirmed_payments"
    )
    confirmed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)


class ShortfallCover(models.Model):
    """Records how a defaulted obligation was covered: holdback -> guarantor -> payout_claim."""
    class Source(models.TextChoices):
        HOLDBACK = "holdback"
        GUARANTOR = "guarantor"
        PAYOUT_CLAIM = "payout_claim"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    group = models.ForeignKey("groups.Group", on_delete=models.PROTECT, related_name="shortfall_covers")
    obligation = models.ForeignKey("cycles.Obligation", on_delete=models.PROTECT, related_name="covers")
    membership = models.ForeignKey("groups.Membership", on_delete=models.PROTECT, related_name="shortfall_covers")
    guarantor = models.ForeignKey("groups.Guarantor", null=True, blank=True, on_delete=models.PROTECT)
    source = models.CharField(max_length=16, choices=Source.choices)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    settled_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
