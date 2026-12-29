import uuid

from django.db import models

from apps.core.models import AppendOnlyModel


class AuditEvent(AppendOnlyModel):
    seq = models.PositiveBigIntegerField(unique=True)
    group_id = models.UUIDField(null=True, blank=True)
    actor_id = models.UUIDField(null=True, blank=True)
    action = models.CharField(max_length=80)
    payload = models.JSONField(default=dict)
    prev_hash = models.CharField(max_length=64)
    hash = models.CharField(max_length=64)
    created_at = models.DateTimeField()

    class Meta:
        indexes = [models.Index(fields=["group_id", "seq"])]


class SecurityEvent(AppendOnlyModel):
    """Append-only log for security-relevant events (failed logins, admin actions, rejections)."""
    event_type = models.CharField(max_length=64)
    actor_id = models.UUIDField(null=True, blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    detail = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [models.Index(fields=["event_type", "created_at"])]


class IncidentCase(models.Model):
    """Tracks serious incidents, suspected fraud, or disputes requiring authorized human review."""
    class Status(models.TextChoices):
        OPEN = "open"
        INVESTIGATING = "investigating"
        ESCALATED = "escalated"
        CLOSED = "closed"

    class Severity(models.TextChoices):
        LOW = "low"
        MEDIUM = "medium"
        HIGH = "high"
        CRITICAL = "critical"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    case_ref = models.CharField(max_length=32, unique=True)
    title = models.CharField(max_length=140)
    category = models.CharField(max_length=48)
    severity = models.CharField(max_length=12, choices=Severity.choices, default=Severity.MEDIUM)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.OPEN)
    summary = models.TextField(max_length=2000)
    group_id = models.UUIDField(null=True, blank=True)
    subject_user_id = models.UUIDField(null=True, blank=True)
    opened_by_id = models.UUIDField()
    resolution_note = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [models.Index(fields=["status", "created_at"])]


class EvidenceExport(AppendOnlyModel):
    """Append-only chain-of-custody record whenever an authorized reviewer exports case evidence."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    incident = models.ForeignKey(IncidentCase, on_delete=models.PROTECT, related_name="exports")
    exported_by_id = models.UUIDField()
    manifest_hash = models.CharField(max_length=64)
    record_counts = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True)


class ComplianceItem(models.Model):
    """Practical Ethiopian regulatory & operational compliance register."""
    class Applicability(models.TextChoices):
        CONFIRMED = "confirmed"
        NOT_APPLICABLE = "not_applicable"
        LEGAL_REVIEW_REQUIRED = "legal_review_required"

    class Status(models.TextChoices):
        PENDING = "pending"
        IN_PROGRESS = "in_progress"
        COMPLETE = "complete"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    requirement = models.CharField(max_length=200)
    source = models.CharField(max_length=160)
    applicability = models.CharField(
        max_length=24, choices=Applicability.choices, default=Applicability.LEGAL_REVIEW_REQUIRED
    )
    owner = models.CharField(max_length=100)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.PENDING)
    evidence = models.TextField(blank=True)
    review_date = models.DateField(null=True, blank=True)
    next_action = models.TextField(blank=True)
    updated_at = models.DateTimeField(auto_now=True)


class ContactMessage(models.Model):
    """Public contact, feedback, and complaint submissions stored for team review."""
    class Category(models.TextChoices):
        COMPLAINT = "complaint"
        QUESTION = "question"
        SUPPORT = "support"
        PARTNERSHIP = "partnership"
        TECHNICAL = "technical"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=120)
    phone = models.CharField(max_length=24, blank=True)
    email = models.EmailField(blank=True)
    category = models.CharField(max_length=20, choices=Category.choices, default=Category.QUESTION)
    message = models.TextField(max_length=2000)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [models.Index(fields=["category", "created_at"])]
