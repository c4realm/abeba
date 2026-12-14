import uuid

from django.conf import settings
from django.db import models


class Cycle(models.Model):
    class Status(models.TextChoices):
        SCHEDULED = "scheduled"
        OPEN = "open"
        CLOSING = "closing"
        CLOSED = "closed"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    group = models.ForeignKey("groups.Group", on_delete=models.CASCADE, related_name="cycles")
    number = models.PositiveSmallIntegerField()
    due_date = models.DateField()  # local (Addis) date; deadline is 23:59:59 that day
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.SCHEDULED)
    recipient = models.ForeignKey("groups.Membership", null=True, blank=True, on_delete=models.PROTECT,
                                  related_name="payout_cycles")

    class Meta:
        unique_together = ("group", "number")


class Obligation(models.Model):
    class Status(models.TextChoices):
        SCHEDULED = "scheduled"
        DUE = "due"
        LATE = "late"
        CURE = "cure"
        DEFAULTED = "defaulted"
        PAID = "paid"
        COVERED = "covered"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    cycle = models.ForeignKey(Cycle, on_delete=models.CASCADE, related_name="obligations")
    membership = models.ForeignKey("groups.Membership", on_delete=models.PROTECT, related_name="obligations")
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.SCHEDULED)
    fee_applied = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    paid_at = models.DateTimeField(null=True, blank=True)
    extension_days = models.PositiveSmallIntegerField(default=0)  # approved hardship, max 3
    dispute_open = models.BooleanField(default=False)

    class Meta:
        unique_together = ("cycle", "membership")
        indexes = [models.Index(fields=["status"])]


class Notice(models.Model):
    class Kind(models.TextChoices):
        REMINDER_48H = "reminder_48h"
        REMINDER_24H = "reminder_24h"
        DEFAULT_NOTICE = "default_notice"
        DEFAULTED = "defaulted"
        GUARANTOR_CLAIM = "guarantor_claim"
        CASH_EXPIRED = "cash_expired"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notices")
    group = models.ForeignKey("groups.Group", null=True, blank=True, on_delete=models.CASCADE, related_name="notices")
    obligation = models.ForeignKey(Obligation, null=True, blank=True, on_delete=models.CASCADE, related_name="notices")
    kind = models.CharField(max_length=24, choices=Kind.choices)
    title = models.CharField(max_length=120)
    body = models.TextField()
    dedup_key = models.CharField(max_length=120, unique=True)
    read_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [models.Index(fields=["user", "read_at"])]


class Dispute(models.Model):
    class Status(models.TextChoices):
        OPEN = "open"
        RESOLVED = "resolved"
        REJECTED = "rejected"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    group = models.ForeignKey("groups.Group", on_delete=models.CASCADE, related_name="disputes")
    obligation = models.ForeignKey(Obligation, on_delete=models.PROTECT, related_name="disputes")
    opened_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="opened_disputes")
    reason = models.TextField(max_length=500)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.OPEN)
    resolution_note = models.TextField(blank=True)
    resolved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="resolved_disputes"
    )
    resolved_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
