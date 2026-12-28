"""Safe, idempotent, production-blocked private data importer for local development."""
import csv
import hashlib
from datetime import date
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.accounts.models import StudentRegistry


def _hash_file_head(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


class Command(BaseCommand):
    help = (
        "Inspect, validate, and optionally import local development data from Data/ "
        "(refuses to run in production; never prints personal information)."
    )

    def add_arguments(self, parser):
        parser.add_argument("--path", type=str, default="", help="Override source directory (defaults to repo Data/).")
        group = parser.add_mutually_exclusive_group()
        group.add_argument("--dry-run", action="store_true", help="Validate without writing to the database.")
        group.add_argument(
            "--commit-local",
            action="store_true",
            help="Explicitly write validated CSV StudentRegistry records to the local dev database.",
        )

    def handle(self, *args, **opts):
        if settings.ENVIRONMENT == "production":
            raise CommandError("Refusing to run import_private_data against a production database.")

        commit = bool(opts["commit_local"])
        repo_root = Path(settings.BASE_DIR).parent
        source_dir = Path(opts["path"]) if opts["path"] else repo_root / "Data"
        if not source_dir.exists() or not source_dir.is_dir():
            raise CommandError(f"Private data directory not found: {source_dir.name}")

        files = sorted(p for p in source_dir.iterdir() if p.is_file())
        if not files:
            self.stdout.write("No files found in private data directory.")
            return

        image_exts = {".jpg", ".jpeg", ".png", ".webp"}
        seen_hashes: set[str] = set()
        duplicate_files = 0
        image_files = 0
        csv_valid_rows: list[dict] = []
        csv_rejected_rows = 0
        unsupported_files = 0

        for f in files:
            ext = f.suffix.lower()
            digest = _hash_file_head(f)
            if digest in seen_hashes:
                duplicate_files += 1
                continue
            seen_hashes.add(digest)

            if ext in image_exts:
                # Image assets (e.g. private document samples) are inventoried safely
                # without inspecting/storing raw personal attributes or printing filenames.
                image_files += 1
            elif ext == ".csv":
                with f.open(newline="", encoding="utf-8") as fh:
                    reader = csv.DictReader(fh)
                    required = {"student_id", "full_name", "institution", "enrolled_until"}
                    if not reader.fieldnames or not required.issubset(set(reader.fieldnames)):
                        csv_rejected_rows += 1
                        continue
                    for row in reader:
                        try:
                            sid = (row.get("student_id") or "").strip()
                            name = (row.get("full_name") or "").strip()
                            inst = (row.get("institution") or "").strip()
                            until = date.fromisoformat((row.get("enrolled_until") or "").strip())
                            if not sid or not name or not inst:
                                csv_rejected_rows += 1
                                continue
                            csv_valid_rows.append(
                                {
                                    "student_id": sid,
                                    "full_name": name,
                                    "institution": inst,
                                    "enrolled_until": until,
                                }
                            )
                        except (ValueError, TypeError):
                            csv_rejected_rows += 1
            else:
                unsupported_files += 1

        created = 0
        updated = 0
        if commit and csv_valid_rows:
            with transaction.atomic():
                for item in csv_valid_rows:
                    _, was_created = StudentRegistry.objects.update_or_create(
                        student_id=item["student_id"],
                        defaults={
                            "full_name": item["full_name"],
                            "institution": item["institution"],
                            "enrolled_until": item["enrolled_until"],
                        },
                    )
                    if was_created:
                        created += 1
                    else:
                        updated += 1

        mode = "COMMIT_LOCAL" if commit else "DRY_RUN"
        # PII-free aggregate summary only.
        self.stdout.write(f"mode={mode}")
        self.stdout.write(f"files_scanned={len(files)}")
        self.stdout.write(f"image_files_inventoried={image_files}")
        self.stdout.write(f"duplicate_files_skipped={duplicate_files}")
        self.stdout.write(f"unsupported_files={unsupported_files}")
        self.stdout.write(f"csv_rows_valid={len(csv_valid_rows)}")
        self.stdout.write(f"csv_rows_rejected={csv_rejected_rows}")
        if commit:
            self.stdout.write(f"student_registry_created={created}")
            self.stdout.write(f"student_registry_updated={updated}")
        if image_files > 0:
            self.stdout.write(
                "note=Image samples are intentionally NOT imported as raw files or logged to protect privacy."
            )
