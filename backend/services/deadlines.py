from datetime import timedelta

from django.conf import settings
from django.core.mail import send_mail
from django.db import transaction

from apps.core.clock import get_now
from apps.cycles.models import Notice, Obligation
from services import audit, ladder, ledger, payout
from services.rules import get_rules

OPEN_STATUSES = ["scheduled", "due", "late", "cure"]


def _emit_notice(user, group, obligation, kind: str, title: str, body: str, dedup_key: str, send_email: bool = False):
    if Notice.objects.filter(dedup_key=dedup_key).exists():
        return False
    Notice.objects.create(
        user=user,
        group=group,
        obligation=obligation,
        kind=kind,
        title=title,
        body=body,
        dedup_key=dedup_key,
    )
    if send_email and user.email and user.email_verified_at is not None:
        send_mail(
            subject=title,
            message=body,
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[user.email],
            fail_silently=True,
        )
    return True


def process_deadlines(now=None) -> dict:
    """Advance every open obligation along the ladder. Safe to run any number of times (idempotent)."""
    now = now or get_now()
    summary = {
        "checked": 0, "transitions": 0, "fees": 0, "defaults": 0,
        "covered": 0, "notices": 0, "payouts_auto_ack": 0,
    }
    with transaction.atomic():
        qs = (Obligation.objects.select_for_update(of=("self",))
              .select_related("cycle__group", "membership__user")
              .filter(status__in=OPEN_STATUSES, cycle__group__status="active"))
        for ob in qs:
            summary["checked"] += 1
            group = ob.cycle.group
            user = ob.membership.user
            rules = get_rules(group)
            deadline = ladder.deadline_at(ob.cycle.due_date, ob.extension_days)

            if now <= deadline:
                if deadline - timedelta(hours=24) <= now:
                    if _emit_notice(
                        user, group, ob, Notice.Kind.REMINDER_24H,
                        f"24h reminder: {group.name} cycle {ob.cycle.number}",
                        f"Your contribution of {ob.amount} ETB is due by {deadline.isoformat()}.",
                        f"rem24:{ob.id}", send_email=True,
                    ):
                        summary["notices"] += 1
                elif deadline - timedelta(hours=48) <= now:
                    if _emit_notice(
                        user, group, ob, Notice.Kind.REMINDER_48H,
                        f"48h reminder: {group.name} cycle {ob.cycle.number}",
                        f"Your contribution of {ob.amount} ETB is due by {deadline.isoformat()}.",
                        f"rem48:{ob.id}", send_email=True,
                    ):
                        summary["notices"] += 1

            new = ladder.evaluate(ob.cycle.due_date, now, paid=False, grace_days=rules["grace_days"],
                                  cure_days=rules["cure_days"], extension_days=ob.extension_days,
                                  dispute_open=ob.dispute_open)
            if new in ("cure", "defaulted") and ob.fee_applied == 0:
                fee = ladder.fee_amount(ob.amount, rules["fee_rate"], rules["fee_cap"])
                ledger.record(group, "fee", fee, membership=ob.membership, cycle=ob.cycle, key=f"fee:{ob.id}")
                ob.fee_applied = fee
                summary["fees"] += 1
                audit.append_event("obligation.fee_applied", {"obligation": str(ob.id), "fee": str(fee)}, group=group)
                if _emit_notice(
                    user, group, ob, Notice.Kind.DEFAULT_NOTICE,
                    f"Default notice ({rules['cure_days']}-day cure): {group.name}",
                    f"Overdue fee {fee} ETB applied. Pay within {rules['cure_days']} days to avoid default.",
                    f"default_notice:{ob.id}", send_email=True,
                ):
                    summary["notices"] += 1
            if new == "defaulted":
                if user.standing == "good":
                    user.standing = "restricted"
                    user.save(update_fields=["standing"])
                summary["defaults"] += 1
                if _emit_notice(
                    user, group, ob, Notice.Kind.DEFAULTED,
                    f"Account restricted: {group.name} cycle {ob.cycle.number}",
                    "Your cure window expired. Your standing is restricted until settled.",
                    f"defaulted:{ob.id}", send_email=True,
                ):
                    summary["notices"] += 1
            if new != ob.status:
                audit.append_event("obligation.status", {"obligation": str(ob.id), "from": ob.status, "to": new},
                                   group=group)
                ob.status = new
                summary["transitions"] += 1
            ob.save()
            if ob.status == Obligation.Status.DEFAULTED and payout.cover_shortfall(ob, allow_payout_claim=False):
                summary["covered"] += 1
                for cover in ob.covers.filter(source="guarantor").select_related("guarantor__guarantor_user"):
                    if cover.guarantor:
                        _emit_notice(
                            cover.guarantor.guarantor_user, group, ob, Notice.Kind.GUARANTOR_CLAIM,
                            f"Guarantor cover triggered: {group.name}",
                            f"You covered {cover.amount} ETB for {user.full_name}.",
                            f"guar_claim:{ob.id}:{cover.guarantor_id}", send_email=True,
                        )
        summary["payouts_auto_ack"] = payout.auto_acknowledge_payouts(now=now)
    return summary
