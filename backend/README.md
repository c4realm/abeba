# Backend (Django + DRF + PostgreSQL)

## Setup
```bash
cd backend
python -m venv .venv
source .venv/bin/activate        # Windows Git Bash: source .venv/Scripts/activate
pip install -r requirements-dev.txt
cp .env.example .env             # set DATABASE_URL (Neon) or leave unset for local SQLite
python manage.py migrate
python manage.py createcachetable
python manage.py createsuperuser # dev-only /admin/ user (+251[79]XXXXXXXX phone)
python manage.py runserver
```

Run all backend and frontend quality gates from the repository root (after `npm ci` in `frontend/`):
```bash
./scripts/check.sh
```

## Ops
Verify that every group's ledger pot balance matches non-ledger source records (read-only; exits non-zero on drift):
```bash
python manage.py ledger_reconcile
python manage.py ledger_reconcile --group <group-uuid>
```
Note: overdue fees are now booked in the ledger only when paid (not when charged). If an existing local dev database has legacy charge-time `fee` rows, delete `backend/db.sqlite3`, re-run `python manage.py migrate`, and run `python manage.py seed_demo` (and `createcachetable`) to recreate clean demo data.

## What exists (spec phases P0 to P3 core)
- `services/` pure business logic: `tiers`, `payout` (holdback, premium; worked example = 7,100 Br), `ladder` (every deadline boundary), `ledger` (insert-only, idempotent), `audit` (hash chain + verify), `deadlines` (idempotent job).
- `apps/` models for users, groups, terms, memberships, cycles, obligations, ledger, payouts, audit.
- Auth: register (no mass assignment), login, refresh (JWT, bcrypt, throttled).
- `POST /api/v1/internal/run-deadlines/` (X-Cron-Token, constant-time compare).
- Guards: append-only ledger and audit, DEBUG/DEMO_MODE refused in production, no Django admin.

## Next (see the spec)
Group/membership/terms-acceptance endpoints, cycle generation, sandbox payment with Idempotency-Key, cover order (holdback, guarantor, payout claim), payouts + set-off, notices/disputes/hardship, password reset (S1), refresh token in HttpOnly cookie, audit anchoring (S4), SecurityEvent log (S9), OpenAPI docs.
