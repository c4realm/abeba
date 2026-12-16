import csv
from datetime import date, timedelta
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from apps.accounts.models import StudentRegistry
from apps.core.clock import get_now
from services.rules import ADDIS


class Command(BaseCommand):
    help = "Seed StudentRegistry records from a CSV file or built-in sample records."

    def add_arguments(self, parser):
        parser.add_argument(
            "--csv",
            type=str,
            help="Path to CSV with columns: student_id,full_name,institution,enrolled_until",
        )
        parser.add_argument("--defaults", action="store_true", help="Seed sample university student records.")

    def handle(self, *args, **opts):
        rows = []
        if opts["csv"]:
            path = Path(opts["csv"])
            if not path.is_file():
                raise CommandError(f"CSV file not found: {path}")
            with path.open(newline="", encoding="utf-8") as fh:
                reader = csv.DictReader(fh)
                for row in reader:
                    rows.append({
                        "student_id": row["student_id"].strip(),
                        "full_name": row["full_name"].strip(),
                        "institution": row["institution"].strip(),
                        "enrolled_until": date.fromisoformat(row["enrolled_until"].strip()),
                    })
        elif opts["defaults"]:
            expiry = get_now().astimezone(ADDIS).date() + timedelta(days=365)
            rows = [
                {
                    "student_id": "AAU-001",
                    "full_name": "Abebe Kebede",
                    "institution": "Addis Ababa University",
                    "enrolled_until": expiry,
                },
                {
                    "student_id": "AAU-002",
                    "full_name": "Sara Tesfaye",
                    "institution": "Addis Ababa University",
                    "enrolled_until": expiry,
                },
                {
                    "student_id": "AAU-003",
                    "full_name": "Dawit Mekonnen",
                    "institution": "Addis Ababa University",
                    "enrolled_until": expiry,
                },
                {
                    "student_id": "SMU-001",
                    "full_name": "Hana Girma",
                    "institution": "St. Mary's University",
                    "enrolled_until": expiry,
                },
            ]
        else:
            raise CommandError("Specify --csv <path> or --defaults.")

        created_count = 0
        updated_count = 0
        for item in rows:
            _, created = StudentRegistry.objects.update_or_create(
                student_id=item["student_id"],
                defaults={
                    "full_name": item["full_name"],
                    "institution": item["institution"],
                    "enrolled_until": item["enrolled_until"],
                },
            )
            if created:
                created_count += 1
            else:
                updated_count += 1

        self.stdout.write(f"StudentRegistry seeded: {created_count} created, {updated_count} updated.")
