"""Platform system administration, database health, incident/evidence export, and compliance ops."""
import hashlib
import secrets
from decimal import Decimal

from django.db import connection, transaction
from django.db.models import Sum

from apps.accounts.models import IdentityVerification, User
from apps.audit.models import AuditEvent, ComplianceItem, EvidenceExport, IncidentCase, SecurityEvent
from apps.cycles.models import Cycle, Dispute, Notice
from apps.groups.models import Group, MessageReport
from apps.money.models import LedgerEntry, Payment, Payout
from services import assistant, audit, commission, fayda, ledger, providers
from services.rules import RuleViolation

DEFAULT_COMPLIANCE_ITEMS = [
    {
        "requirement": "Confirm platform regulatory role (software provider vs payment intermediary vs fund custodian)",
        "source": "National Payment System Proclamation & NBE Directives",
        "applicability": ComplianceItem.Applicability.LEGAL_REVIEW_REQUIRED,
        "owner": "Founders / Legal Counsel",
        "status": ComplianceItem.Status.PENDING,
        "next_action": "Obtain written legal opinion before enabling real-money collection or payouts.",
    },
    {
        "requirement": "Payment service provider merchant agreements (Telebirr, CBE Birr / gateway, eBirr)",
        "source": "Provider Developer & Merchant Agreements",
        "applicability": ComplianceItem.Applicability.CONFIRMED,
        "owner": "Operations / Business",
        "status": ComplianceItem.Status.PENDING,
        "next_action": "Apply for merchant sandbox credentials and keep production collection disabled until approved.",
    },
    {
        "requirement": "Personal data minimization, lawful basis, consent records, and retention policy",
        "source": "Personal Data Protection Proclamation No. 1321/2024",
        "applicability": ComplianceItem.Applicability.LEGAL_REVIEW_REQUIRED,
        "owner": "Security / Legal Counsel",
        "status": ComplianceItem.Status.IN_PROGRESS,
        "evidence": "Minimal Fayda claim storage implemented; separate contractual vs data consent notices added.",
        "next_action": "Complete formal DPIA and retention schedule review with Ethiopian legal counsel.",
    },
    {
        "requirement": "Fayda eSignet relying-party onboarding and data-use compliance",
        "source": "National ID Program (Fayda) Partner Portal",
        "applicability": ComplianceItem.Applicability.LEGAL_REVIEW_REQUIRED,
        "owner": "Product / Legal Counsel",
        "status": ComplianceItem.Status.PENDING,
        "next_action": "Complete organizational partner registration; keep mock simulation labelled explicitly.",
    },
    {
        "requirement": "Transparent pricing disclosure & informed consent for 2% annual platform service commission",
        "source": "Consumer Financial Protection Principles",
        "applicability": ComplianceItem.Applicability.LEGAL_REVIEW_REQUIRED,
        "owner": "Product / Legal Counsel",
        "status": ComplianceItem.Status.IN_PROGRESS,
        "evidence": "Commission separated from 2% early-recipient premium and gated behind feature flag (default off).",
        "next_action": "Finalize pricing wording and obtain legal review before flipping flag on.",
    },
    {
        "requirement": "Business merchant settlement accounts (no personal bank accounts for collections)",
        "source": "Internal Financial Control & NBE Governance",
        "applicability": ComplianceItem.Applicability.CONFIRMED,
        "owner": "Finance / Founders",
        "status": ComplianceItem.Status.PENDING,
        "next_action": "Establish audited corporate settlement account prior to production launch.",
    },
]


def ensure_default_compliance_items() -> None:
    if ComplianceItem.objects.exists():
        return
    for item in DEFAULT_COMPLIANCE_ITEMS:
        ComplianceItem.objects.create(**item)


def get_database_health() -> dict:
    db_ok = True
    error = None
    try:
        with connection.cursor() as cur:
            cur.execute("SELECT 1")
            cur.fetchone()
    except Exception:
        db_ok = False
        error = "Database ping failed"
    return {
        "engine": connection.vendor,
        "healthy": db_ok,
        "error": error,
        "append_only_triggers": (
            "postgresql_triggers_enabled"
            if connection.vendor == "postgresql"
            else "model_level_only_sqlite"
        ),
    }


def get_platform_overview() -> dict:
    ensure_default_compliance_items()
    ok, first_bad_seq, audit_count = audit.verify_chain()
    audit_status = {
        "ok": ok,
        "first_bad_seq": first_bad_seq,
        "count": audit_count,
        "head_hash": audit.head_hash(),
    }

    verified_contrib = Decimal(
        Payment.objects.filter(status=Payment.Status.CONFIRMED).aggregate(t=Sum("amount"))["t"]
        or Decimal("0.00")
    ).quantize(Decimal("0.01"))
    payouts_total = Decimal(
        Payout.objects.aggregate(t=Sum("net"))["t"] or Decimal("0.00")
    ).quantize(Decimal("0.01"))

    drift_groups = 0
    total_drift = Decimal("0.00")
    for grp in Group.objects.filter(status__in=(Group.Status.ACTIVE, Group.Status.COMPLETED)):
        rec = ledger.reconcile(grp)
        if rec.drift != Decimal("0.00"):
            drift_groups += 1
            total_drift += abs(rec.drift)

    return {
        "platform": {
            "total_users": User.objects.count(),
            "active_groups": Group.objects.filter(status=Group.Status.ACTIVE).count(),
            "recruiting_groups": Group.objects.filter(status=Group.Status.RECRUITING).count(),
            "completed_groups": Group.objects.filter(status=Group.Status.COMPLETED).count(),
            "dissolved_groups": Group.objects.filter(status=Group.Status.DISSOLVED).count(),
            "open_cycles": Cycle.objects.filter(status=Cycle.Status.OPEN).count(),
            "users_unverified_email": User.objects.filter(email_verified_at__isnull=True).count(),
            "fayda_verified_users": IdentityVerification.objects.filter(
                status=IdentityVerification.Status.VERIFIED
            ).values("user_id").distinct().count(),
        },
        "financial": {
            "confirmed_payments_total": str(verified_contrib),
            "pending_payments": Payment.objects.filter(status=Payment.Status.PENDING_ACK).count(),
            "failed_payments": Payment.objects.filter(status=Payment.Status.FAILED).count(),
            "reversed_payments": Payment.objects.filter(
                normalized_state=Payment.NormalizedState.REVERSED
            ).count(),
            "pending_payouts": Payout.objects.filter(status=Payout.Status.PENDING).count(),
            "completed_payouts": Payout.objects.exclude(status=Payout.Status.PENDING).count(),
            "payouts_net_total": str(payouts_total),
            "ledger_entries_count": LedgerEntry.objects.count(),
            "reconciliation_drift_groups": drift_groups,
            "reconciliation_total_drift": str(total_drift),
            "commission_rate": str(commission.get_commission_rate()),
            "commission_collection_enabled": commission.is_commission_collection_enabled(),
        },
        "integrations": [
            *providers.list_provider_statuses(),
            {
                "provider": "fayda_esignet",
                "environment": fayda.fayda_status_summary()["environment"],
                "credentials_configured": fayda.fayda_status_summary()["credentials_configured"],
                "enabled": fayda.fayda_status_summary()["enabled"],
                "status": fayda.fayda_status_summary()["status"],
                "production_access": fayda.fayda_status_summary()["production_access"],
                "last_webhook_at": None,
                "note": "Official OIDC PKCE S256 partner credentials required.",
            },
            {
                "provider": "addis_ai",
                "environment": "backend_proxy",
                "credentials_configured": assistant.is_assistant_configured(),
                "enabled": assistant.is_assistant_configured(),
                "status": assistant.assistant_status_summary()["status"],
                "production_access": "backend_only",
                "last_webhook_at": None,
                "note": assistant.assistant_status_summary()["note"],
            },
        ],
        "database": get_database_health(),
        "audit": audit_status,
        "compliance_ops": {
            "open_disputes": Dispute.objects.filter(status=Dispute.Status.OPEN).count(),
            "open_incidents": IncidentCase.objects.exclude(status=IncidentCase.Status.CLOSED).count(),
            "open_message_reports": MessageReport.objects.filter(status=MessageReport.Status.OPEN).count(),
            "pending_compliance_items": ComplianceItem.objects.exclude(
                status=ComplianceItem.Status.COMPLETE
            ).count(),
            "security_events_count": SecurityEvent.objects.count(),
        },
    }


@transaction.atomic
def open_incident_case(
    actor: User,
    *,
    title: str,
    category: str,
    severity: str,
    summary: str,
    group_id=None,
    subject_user_id=None,
) -> IncidentCase:
    ref = f"INC-{secrets.token_hex(4).upper()}"
    case = IncidentCase.objects.create(
        case_ref=ref,
        title=title.strip()[:140],
        category=category.strip()[:48],
        severity=severity,
        summary=summary.strip()[:2000],
        group_id=group_id,
        subject_user_id=subject_user_id,
        opened_by_id=actor.id,
    )
    audit.append_event(
        "admin.incident_opened",
        {"case_ref": ref, "severity": severity, "category": category},
        actor=actor,
    )
    return case


@transaction.atomic
def build_evidence_package(actor: User, incident_id) -> dict:
    """Build a traceable evidence manifest for authorized human review.

    Never auto-accuses or auto-reports to external authorities.
    Logs every export in the append-only EvidenceExport table.
    """
    case = IncidentCase.objects.select_for_update().filter(pk=incident_id).first()
    if not case:
        raise RuleViolation("not_found", "Incident case not found.")

    group_data = None
    terms_data = []
    payments_data = []
    payouts_data = []
    ledger_data = []
    disputes_data = []
    notices_data = []
    audit_data = []

    if case.group_id:
        group = Group.objects.filter(pk=case.group_id).first()
        if group:
            group_data = {
                "id": str(group.id),
                "name": group.name,
                "status": group.status,
                "member_count": group.member_count,
                "contribution": str(group.contribution),
                "payout_model": group.payout_model,
                "lottery_seed": group.lottery_seed,
            }
            terms_data = [
                {
                    "version": t.version,
                    "terms_hash": t.terms_hash,
                    "frozen_at": t.frozen_at.isoformat() if t.frozen_at else None,
                }
                for t in group.terms.order_by("version")
            ]
            payments_data = [
                {
                    "id": str(p.id),
                    "reference": p.reference,
                    "provider": p.provider,
                    "method": p.method,
                    "amount": str(p.amount),
                    "status": p.status,
                    "normalized_state": p.normalized_state,
                    "created_at": p.created_at.isoformat(),
                }
                for p in Payment.objects.filter(group=group).order_by("created_at")
            ]
            payouts_data = [
                {
                    "id": str(po.id),
                    "receipt_no": po.receipt_no,
                    "gross": str(po.gross),
                    "premium": str(po.premium),
                    "holdback": str(po.holdback),
                    "setoff": str(po.setoff),
                    "net": str(po.net),
                    "status": po.status,
                }
                for po in Payout.objects.filter(cycle__group=group).order_by("cycle__number")
            ]
            ledger_data = [
                {
                    "id": str(le.id),
                    "kind": le.kind,
                    "amount": str(le.amount),
                    "idempotency_key": le.idempotency_key,
                    "created_at": le.created_at.isoformat(),
                }
                for le in LedgerEntry.objects.filter(group=group).order_by("created_at")
            ]
            disputes_data = [
                {
                    "id": str(d.id),
                    "status": d.status,
                    "reason": d.reason,
                    "resolution_note": d.resolution_note,
                    "created_at": d.created_at.isoformat(),
                }
                for d in Dispute.objects.filter(group=group).order_by("created_at")
            ]
            notices_data = [
                {
                    "id": str(n.id),
                    "kind": n.kind,
                    "title": n.title,
                    "created_at": n.created_at.isoformat(),
                }
                for n in Notice.objects.filter(group=group).order_by("created_at")
            ]
            audit_data = [
                {
                    "seq": a.seq,
                    "action": a.action,
                    "hash": a.hash,
                    "prev_hash": a.prev_hash,
                    "created_at": a.created_at.isoformat(),
                }
                for a in AuditEvent.objects.filter(group_id=group.id).order_by("seq")
            ]

    counts = {
        "terms": len(terms_data),
        "payments": len(payments_data),
        "payouts": len(payouts_data),
        "ledger_entries": len(ledger_data),
        "disputes": len(disputes_data),
        "notices": len(notices_data),
        "audit_events": len(audit_data),
    }
    package = {
        "case": {
            "case_ref": case.case_ref,
            "title": case.title,
            "category": case.category,
            "severity": case.severity,
            "status": case.status,
            "summary": case.summary,
        },
        "review_notice": (
            "Prepared for authorized human review only. Not an accusation or automatic external filing."
        ),
        "group": group_data,
        "terms": terms_data,
        "payments": payments_data,
        "payouts": payouts_data,
        "ledger_entries": ledger_data,
        "disputes": disputes_data,
        "notices": notices_data,
        "audit_events": audit_data,
        "record_counts": counts,
    }
    manifest_hash = hashlib.sha256(audit.canonical(package).encode("utf-8")).hexdigest()
    export_row = EvidenceExport.objects.create(
        incident=case,
        exported_by_id=actor.id,
        manifest_hash=manifest_hash,
        record_counts=counts,
    )
    audit.append_event(
        "admin.evidence_exported",
        {"case_ref": case.case_ref, "export_id": str(export_row.id), "manifest_hash": manifest_hash},
        actor=actor,
    )
    package["manifest_hash"] = manifest_hash
    package["export_id"] = str(export_row.id)
    package["exported_at"] = export_row.created_at.isoformat()
    return package
