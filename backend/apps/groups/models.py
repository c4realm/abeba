import secrets
import uuid

from django.conf import settings
from django.db import models


def new_invite_code():
    return secrets.token_urlsafe(8)[:10]


class Group(models.Model):
    class Status(models.TextChoices):
        DRAFT = "draft"
        RECRUITING = "recruiting"
        LOCKED = "locked"
        ACTIVE = "active"
        COMPLETED = "completed"
        DISSOLVED = "dissolved"

    class PayoutModel(models.TextChoices):
        ROTATIONAL = "rotational"
        LOTTERY = "lottery"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organizer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="organized_groups")
    name = models.CharField(max_length=80)
    member_count = models.PositiveSmallIntegerField()  # N
    contribution = models.DecimalField(max_digits=12, decimal_places=2)  # C, in ETB
    frequency = models.CharField(max_length=10, default="monthly")  # weekly | biweekly | monthly
    payout_model = models.CharField(max_length=12, choices=PayoutModel.choices, default=PayoutModel.ROTATIONAL)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.DRAFT)
    invite_code = models.CharField(max_length=16, unique=True, default=new_invite_code)
    student_only = models.BooleanField(default=False)
    lottery_seed = models.CharField(max_length=64, blank=True)
    start_date = models.DateField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)


class GroupTerms(models.Model):
    """Versioned rules. terms_hash is what each member accepts. Frozen at lock."""
    group = models.ForeignKey(Group, on_delete=models.CASCADE, related_name="terms")
    version = models.PositiveIntegerField(default=1)
    terms_json = models.JSONField(default=dict)  # keys: see services/rules.py
    terms_hash = models.CharField(max_length=64)
    frozen_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        unique_together = ("group", "version")


class Membership(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending"
        APPROVED = "approved"
        ACTIVE = "active"
        REPLACED = "replaced"
        REMOVED = "removed"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    group = models.ForeignKey(Group, on_delete=models.CASCADE, related_name="memberships")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="memberships")
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING)
    tier_request = models.CharField(max_length=8, blank=True)  # early | middle | late
    tier = models.CharField(max_length=8, blank=True)
    slot = models.PositiveSmallIntegerField(null=True, blank=True)
    accepted_terms_hash = models.CharField(max_length=64, blank=True)
    accepted_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["group", "user"], name="one_membership_per_user_per_group"),
            models.UniqueConstraint(fields=["group", "slot"], name="unique_slot_per_group",
                                    condition=models.Q(slot__isnull=False)),
        ]


class Guarantor(models.Model):
    """Nominated guarantor who replaces holdback and covers defaults up to max_liability."""
    class Status(models.TextChoices):
        PENDING = "pending"
        ACCEPTED = "accepted"
        REJECTED = "rejected"
        REVOKED = "revoked"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    group = models.ForeignKey(Group, on_delete=models.CASCADE, related_name="guarantors")
    guaranteed_membership = models.ForeignKey(Membership, on_delete=models.CASCADE, related_name="guarantors")
    guarantor_user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="guarantees")
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING)
    max_liability = models.DecimalField(max_digits=12, decimal_places=2)
    accepted_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["guaranteed_membership", "guarantor_user"],
                name="unique_guarantor_per_membership",
            ),
        ]


class GroupMessage(models.Model):
    """Private group communication message or organizer announcement (server-authorized per group)."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    group = models.ForeignKey(Group, on_delete=models.CASCADE, related_name="messages")
    sender = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="group_messages")
    body = models.TextField(max_length=2000)
    is_announcement = models.BooleanField(default=False)
    is_removed = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [models.Index(fields=["group", "created_at"])]


class MessageReport(models.Model):
    """Auditable report for moderating inappropriate group messages."""
    class Status(models.TextChoices):
        OPEN = "open"
        REVIEWED = "reviewed"
        DISMISSED = "dismissed"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    message = models.ForeignKey(GroupMessage, on_delete=models.CASCADE, related_name="reports")
    reported_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="message_reports"
    )
    reason = models.CharField(max_length=500)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.OPEN)
    resolution_note = models.TextField(blank=True)
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="reviewed_reports"
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["message", "reported_by"], name="one_report_per_user_per_message"),
        ]


class GroupMessageRead(models.Model):
    """Tracks when a member last read a group's discussion thread for accurate unread badges."""
    group = models.ForeignKey(Group, on_delete=models.CASCADE, related_name="message_reads")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="group_message_reads")
    last_read_at = models.DateTimeField()

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["group", "user"], name="unique_group_message_read"),
        ]


class DirectMessage(models.Model):
    """Private 1-on-1 message between members sharing an Equb circle (or platform support/admin)."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    sender = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="sent_direct_messages"
    )
    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="received_direct_messages"
    )
    body = models.TextField(max_length=2000)
    read_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [
            models.Index(fields=["recipient", "read_at"]),
            models.Index(fields=["sender", "recipient", "created_at"]),
        ]
