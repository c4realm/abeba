import secrets
from datetime import date, timedelta

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from apps.accounts.models import StudentRegistry, User
from apps.core.clock import get_now
from apps.groups.models import Group
from services import groups as group_service
from services.rules import ADDIS


class Command(BaseCommand):
    help = "Idempotently seed demo users, student registry rows, and an active 3-member Equb (non-production only)."

    def add_arguments(self, parser):
        parser.add_argument("--password", type=str, default="", help="Demo account password (generated if omitted).")

    def handle(self, *args, **opts):
        if (not settings.DEMO_MODE and not settings.DEBUG) or settings.ENVIRONMENT == "production":
            raise CommandError("seed_demo requires DEBUG=1 or DEMO_MODE=1 outside production")

        raw_pw = opts["password"] or secrets.token_urlsafe(12)
        now = get_now()
        today = now.astimezone(ADDIS).date()

        specs = [
            ("+251911000900", "Demo Admin", "admin@abeba.local", User.Role.ADMIN, None),
            ("+251911000901", "Demo Organizer", "organizer@abeba.local", User.Role.MEMBER, "AAU-101"),
            ("+251911000902", "Demo Member Two", "member2@abeba.local", User.Role.MEMBER, "AAU-102"),
            ("+251911000903", "Demo Member Three", "member3@abeba.local", User.Role.MEMBER, "AAU-103"),
        ]

        users = {}
        for phone, name, email, role, sid in specs:
            if sid:
                StudentRegistry.objects.update_or_create(
                    student_id=sid,
                    defaults={
                        "full_name": name,
                        "institution": "Addis Ababa University",
                        "enrolled_until": today + timedelta(days=365),
                    },
                )
            user, created = User.objects.get_or_create(
                phone=phone,
                defaults={
                    "full_name": name,
                    "email": email,
                    "email_verified_at": now,
                    "birth_date": date(2000, 1, 1),
                    "role": role,
                    "student_id": sid,
                },
            )
            if created:
                user.set_password(raw_pw)
                user.save(update_fields=["password"])
            users[phone] = user

        org = users["+251911000901"]
        m2_user = users["+251911000902"]
        m3_user = users["+251911000903"]

        if not Group.objects.filter(organizer=org, name="Demo Bloom Equb").exists():
            group = group_service.create_group(org, "Demo Bloom Equb", 3, "1000.00", "monthly")
            group_service.open_recruiting(group, org)
            m2 = group_service.join_group(m2_user, group.invite_code, tier_request="middle")
            m3 = group_service.join_group(m3_user, group.invite_code, tier_request="late")
            group_service.approve_member(group, org, m2.id)
            group_service.approve_member(group, org, m3.id)
            digest = group.terms.order_by("-version").first().terms_hash
            for u in (org, m2_user, m3_user):
                group_service.accept_terms(group, u, digest)
            group_service.lock_group(group, org)
            group_service.start_group(group, org, first_due_date=today + timedelta(days=7))
            self.stdout.write(f"Created active demo group '{group.name}' ({group.id}).")
        else:
            self.stdout.write("Demo group 'Demo Bloom Equb' already exists.")

        if not opts["password"]:
            self.stdout.write(f"Generated demo password for newly created accounts: {raw_pw}")
