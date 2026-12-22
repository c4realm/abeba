"""Read-only management command to verify ledger pot balances against source records."""
import uuid
from decimal import Decimal

from django.core.management.base import BaseCommand, CommandError

from apps.groups.models import Group
from services import ledger


class Command(BaseCommand):
    help = "Verify ledger pot balance matches non-ledger source records for one or all groups (read-only)."

    def add_arguments(self, parser):
        parser.add_argument("--group", type=str, default=None, help="Optional group UUID to reconcile.")

    def handle(self, *args, **opts):
        group_arg = opts["group"]
        if group_arg:
            try:
                group_id = uuid.UUID(group_arg)
            except ValueError as err:
                raise CommandError(f"Invalid group UUID: {group_arg}") from err
            groups = list(Group.objects.filter(pk=group_id))
            if not groups:
                raise CommandError(f"Group not found: {group_arg}")
        else:
            groups = list(Group.objects.order_by("created_at", "id"))

        if not groups:
            self.stdout.write("No groups found.")
            return

        drifted = 0
        for group in groups:
            res = ledger.reconcile(group)
            status = "OK" if res.drift == Decimal("0.00") else "DRIFT"
            self.stdout.write(
                f"[{status}] group={res.group_id} name={group.name!r} "
                f"pot={res.pot_balance} expected={res.expected_pot} drift={res.drift} "
                f"uncollected_guarantor_cover={res.uncollected_guarantor_cover}"
            )
            if res.drift != Decimal("0.00"):
                drifted += 1

        if drifted:
            raise CommandError(f"Reconciliation failed: {drifted} group(s) with non-zero drift.")
