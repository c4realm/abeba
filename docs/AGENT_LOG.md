# Agent session log
Agents append one entry per session. Humans read this to track and explain the work.

## Template
- **Date / agent / mode:**
- **Issue:** #
- **What changed (files):**
- **Checks run (result of ./scripts/check.sh):**
- **Open questions / risks:**
- **Next step:**

## 2026-12-03 · Antigravity · feat/backend-db
- **Issue:** Backend & Database implementation on `feat/backend-db` (merged `origin/feat/create-group`)
- **What changed (files):**
  - Accounts: `backend/apps/accounts/models.py` (`User.birth_date`, `AuthToken`), `migrations/0002_*`, `backend/services/accounts.py`, `backend/apps/accounts/{serializers,views,urls}.py` (profile `me/`, single-use email verification & password reset, `HttpOnly` refresh cookie + logout + `SecurityEvent` logging).
  - Groups & Guarantors: `backend/apps/groups/models.py` (`Guarantor`), `migrations/0002_*`, `backend/services/groups.py`, `backend/services/guarantors.py`, `backend/apps/groups/{serializers,views,urls}.py` (open recruiting, join by invite code, student registry check, approve/remove members, terms acceptance, lock, start + cycle/obligation generation, guarantor nomination/response).
  - Payments, Payouts & Shortfall Cover: `backend/apps/money/models.py` (`Payment`, `ShortfallCover`, `Payout.paid_at`/`acknowledged_at`, `LedgerEntry` index), `migrations/0002..0004`, `backend/services/{ledger,payments,payout}.py`, `backend/apps/money/{serializers,views,urls}.py` (idempotent sandbox & cash payments, cash ack, ledger summary, cycle close with holdback/premium/setoff, holdback release, late bonus, payout ack & 72h auto-ack, cover order `holdback -> guarantor -> payout_claim`).
  - Cycles, Notices, Disputes, Admin & CI fix: `backend/apps/cycles/models.py` (`Notice`, `Dispute`, `Obligation` index), `migrations/0002_*`, `backend/apps/cycles/{serializers,views,urls}.py`, `backend/services/{cycles,deadlines,audit,rules,ladder}.py`, `backend/apps/audit/{models,migrations/0002_*}.py` (`SecurityEvent`), `backend/apps/core/{views,urls}.py`, `backend/config/{urls,settings,settings_test}.py`, `.github/workflows/deadlines.yml` (`/api/v1/internal/run-deadlines/`).
  - Tests: `backend/tests/conftest.py`, `test_accounts_api.py`, `test_group_lifecycle_api.py`, `test_payments_ledger_api.py`, `test_payouts_cover_api.py`, `test_disputes_notices_admin_api.py`.
- **Checks run:** `ruff check .` (passed), `pytest -v` (50 passed), `bandit -q -r apps services config -ll` (0 findings), `pip-audit` (no known vulnerabilities), `manage.py check` (0 issues), `manage.py makemigrations --check --dry-run` (no changes detected), `manage.py migrate` (all applied). Note: `./scripts/check.sh` fails locally on `pip-audit -r` due to missing OS `python3.12-venv` (`ensurepip`) and `gitleaks` not installed; running `pip-audit` directly inside `backend/.venv` passes.
- **Open questions / risks:** Test `SECRET_KEY` fallback triggers JWT key-length warning (set >=32-byte `SECRET_KEY` in staging/prod `.env`); git user identity is not yet configured in local git config so changes are uncommitted on `feat/backend-db`; PostgreSQL DB testing against Neon remains to be verified once `DATABASE_URL` is provided.
- **Next step:** Review diff on `feat/backend-db`, commit changes, verify against PostgreSQL (`DATABASE_URL`), and begin frontend integration.
