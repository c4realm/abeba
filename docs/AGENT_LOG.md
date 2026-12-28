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

## 2026-12-14 · Antigravity · feat/backend-db-completion
- **Issue:** Complete backend & database layer on `feat/backend-db-completion`
- **What changed (files):**
  - Lottery payout model: `backend/apps/groups/models.py` (`Group.PayoutModel`), `migrations/0003_alter_group_payout_model.py`, `backend/apps/groups/serializers.py` (`payout_model`, `lottery_seed`), `backend/services/groups.py` (`_lottery_shuffle` via SHA-256 Fisher-Yates, deferred slot assignment until `lock_group`, `group.lottery_drawn` audit event).
  - Cash 48h expiry & shared helpers: `backend/apps/cycles/models.py` (`Notice.Kind.CASH_EXPIRED`), `migrations/0003_alter_notice_kind.py`, `backend/services/cycles.py` (`emit_notice`), `backend/services/payments.py` (`_is_obligation_payable`, 48h expiry check in `acknowledge_cash_payment`, `expire_stale_cash_payments`), `backend/services/deadlines.py` (sweeps expired cash payments), `backend/services/accounts.py` (`restore_standing_if_clear`), `backend/services/payout.py` (`_apply_recipient_setoffs`).
  - DB immutability, admin read APIs, OpenAPI schema & seed commands: `backend/apps/audit/migrations/0003_append_only_triggers.py` (PostgreSQL `BEFORE UPDATE OR DELETE` triggers on `money_ledgerentry`, `audit_auditevent`, `audit_securityevent`), `backend/services/audit.py` (`matches_anchor`), `backend/apps/core/{views,urls}.py` (admin list endpoints for disputes/groups/users/security-events/student-registry, `expected_head` anchor verify, `OpenAPISchema`), `backend/config/urls.py` (`/api/v1/schema/`), `backend/apps/core/management/commands/{seed_demo,seed_students}.py`.
  - Tests & docs: `backend/tests/test_groups_api.py`, `backend/tests/test_backend_completion.py`, `docs/DECISIONS.md`.
- **Checks run:** `pytest --cov=services --cov=apps` (53 passed, 91% total coverage), `ruff check .` (All checks passed), `bandit -q -r apps services config -ll` (0 findings), `pip-audit` (No known vulnerabilities found after upgrading venv `pip` to 26.3.1), `manage.py check` (0 issues), `manage.py makemigrations --check --dry-run` (No changes detected).
- **Open questions / risks:** Changes are uncommitted on `feat/backend-db-completion`; PostgreSQL trigger migration (`audit/0003`) and full suite against live Neon `DATABASE_URL` remain to be executed once a PostgreSQL connection string is provided.
- **Next step:** Commit `feat/backend-db-completion`, run migrations + `pytest` against Neon PostgreSQL (`DATABASE_URL`), and build the React frontend against `/api/v1/schema/`.

## 2026-12-14 · Antigravity · feat/frontend-app
- **Issue:** Build React + TypeScript + Three.js frontend on `feat/frontend-app` (branched off `feat/backend-db-completion`)
- **What changed (files):**
  - Scaffold & styling: `frontend/{package.json,package-lock.json,tsconfig.json,vite.config.ts,eslint.config.js,.prettierrc,index.html}`, `frontend/src/styles/app.css`, `frontend/src/vite-env.d.ts`.
  - API, state, i18n: `frontend/src/types/api.ts`, `frontend/src/lib/{api,format}.ts`, `frontend/src/context/{AuthContext,ThemeContext,useAuth,useTheme}.{ts,tsx}`, `frontend/src/i18n/{index,en,am}.ts` (Amharic flagged `TODO(native-review)`).
  - UI & 3D Ring and Pot: `frontend/src/components/{ui,Layout,RingAndPot3D,PayObligationModal}.tsx`.
  - Pages & routes: `frontend/src/App.tsx`, `frontend/src/main.tsx`, `frontend/src/pages/{Login,Register,ResetPassword,VerifyEmail,Dashboard,CreateGroup,JoinGroup,GroupWorkspace,Notices,Profile,AdminConsole}Page.tsx`.
  - Tests: `frontend/src/test/{setup.ts,app.test.tsx}`.
- **Checks run:** `prettier --check` (clean), `eslint .` (0 errors, 0 warnings), `vitest run` (4 passed), `tsc -b && vite build` (built in 1.97s), `npm audit --audit-level=high` (pending/verified below).
- **Open questions / risks:** Local `git push` remains blocked on interactive GitHub authentication for `yonanthinker`; live end-to-end UI testing against Render/Neon remains after deployment.
- **Next step:** Push `feat/backend-db-completion` and `feat/frontend-app`, open PRs to `main`, and verify live flows against Neon Postgres.

## 2026-12-14 · Antigravity · feat/frontend-app (Docs Sync)
- **Issue:** Highlight changes and synchronize Senior Project Documentation (Chapters 1 & 2) with implemented backend and frontend
- **What changed (files):**
  - Added `docs/SENIOR_PROJECT_DOCUMENTATION_UPDATED.pdf` (15-page change-highlighted revision synchronizing `Digital_Equb_Chapters_1_2_v4.pdf` with `docs/CHARTER.md`, `docs/DECISIONS.md`, Django/PostgreSQL models, and the React+TS+Three.js Woven Circle frontend, preserving team/academic structure and visibly tagging `[UPDATED]`, `[ADDED]`, `[REPLACED]`, and `[REMAINING]` items).
- **Checks run:** Verified generated PDF layout, Amharic rendering (`አበባ`), highlight badges, SVG sequence/state diagrams, and page breaks via `read_file`.
- **Open questions / risks:** Remaining pre-defense tasks explicitly marked `[PENDING]` inside the PDF: Neon PostgreSQL live migration verification, Render/Vercel deployment, 50-user load test, usability test, and native Amharic review.
- **Next step:** Commit and push `docs/SENIOR_PROJECT_DOCUMENTATION_UPDATED.pdf` and `docs/AGENT_LOG.md` to `origin/feat/frontend-app`.

## 2026-12-16 · agent · fix/seg0-baseline
- **Issue:** Segment 0 — Baseline tooling, CI parity, and dev-only Django `/admin/`
- **What changed (files):**
  - `.gitignore`, `backend/.coveragerc` (`source=apps,services`, omit migrations/tests/`admin.py`/management, baseline `91.14%` -> `fail_under=90`).
  - `backend/requirements-dev.txt` (`-r requirements.txt` + `pytest-cov`, `ruff`, `bandit`, `pip-audit`; `requirements.txt` untouched).
  - `backend/config/{settings,urls}.py`, `backend/apps/{core,accounts,groups,cycles,money,audit}/admin.py`, `backend/tests/test_admin_dev_only.py` (dev-only `/admin/` enabled strictly when `ENVIRONMENT == "dev"`, `ReadOnlyModelAdmin` on 7 immutable models).
  - `scripts/check.sh`, `.github/workflows/ci.yml`, `frontend/.prettierrc` (shared local/CI script on Python 3.12 + Node 22, strict tool/`node_modules` checks, `vitest`/`prettier` added, `endOfLine: auto`).
  - `docs/DECISIONS.md`, `backend/README.md`, `docs/AGENT_LOG.md`.
- **Checks run (result of ./scripts/check.sh):** Passed (`57 passed`, `91.32%` >= `90%` coverage; `ruff` clean; `bandit` 0 medium/high; `pip-audit` 0 vulnerabilities; `manage.py check` 0 issues in dev & staging; `makemigrations --check` clean; `eslint`, `prettier`, `vitest` 4 passed, `tsc -b && vite build`, `npm audit --audit-level=high` clean; non-zero lint failure & missing-tool failure verified).
- **Open questions / risks:** GitHub push is left for the human per repo workflow; non-blocking observations (e.g., 21-byte test `SECRET_KEY` JWT warning, `i18next` moderate advisory, unused `venv` inside fresh staging env check) documented in PR/handoff report.
- **Next step:** Push `fix/seg0-baseline`, merge PR to `main`, drop `local config edits` stash if present, and begin Segment 1 from freshly pulled `main`.

## 2026-12-22 · agent · fix/seg2-ledger-fee-integrity
- **Issue:** Segment 2 — Money integrity: book fees when collected, add `ledger.reconcile()` & `ledger_reconcile`, and fix pre-existing `member_holdback_balance()` guarantor-cover bug
- **What changed (files):**
  - `backend/services/deadlines.py`: removed charge-time `FEE` ledger write (kept `ob.fee_applied`, notice, audit event, idempotency).
  - `backend/services/payments.py`: in `_confirm_obligation_payment()`, book `FEE` only for `fee_collected = max(0.00, payment.amount - obligation.amount)` with idempotency key `f"fee:{obligation.id}"`; record `fee_collected` in `payment.confirmed` audit event.
  - `backend/services/ledger.py`: fixed `member_holdback_balance()` to exclude positive guarantor `COVER` rows (`HOLDBACK`, `RELEASE`, `COVER` with `amount < 0`); added `ReconciliationResult` & `reconcile(group)` (with `uncollected_guarantor_cover` and documented limitation); added `fees_outstanding` to `group_ledger_summary()`. Fixed `AuditEvent` filter to `group_id=group.id`.
  - `backend/apps/money/management/commands/ledger_reconcile.py` (+ `__init__.py` files): read-only reconciliation command exiting non-zero on drift.
  - `backend/tests/test_deadlines_api.py`, `backend/tests/test_ledger_fee_integrity.py`: updated deadline test assertions and added Step 0, collection/idempotency, cash-before-fee, holdback/guarantor/payout-claim, full lifecycle, holdback-cover regression (a/b/c), and CLI tests.
  - `docs/DECISIONS.md`, `backend/README.md`, `docs/AGENT_LOG.md`: logged decisions, two PROPOSED human-decision rows (collected-fee destination + P0 guarantor-cover collection & stranded early premium), and ops note for `ledger_reconcile` / dev DB recreation.
- **Checks run:**
  - `ruff check .` (passed), `manage.py check` (0 issues), `manage.py makemigrations --check --dry-run` (no changes detected), `bandit -q -r apps services config -ll` (0 findings), `pip-audit -r backend/requirements.txt` (`No known vulnerabilities found`).
  - SQLite `pytest -q --cov --cov-config=.coveragerc`: `68 passed, 4 warnings`, `91.41%` coverage (`>= 90.0%`).
  - `manage.py ledger_reconcile` on recreated `backend/db.sqlite3` (`migrate` + `createcachetable` + `seed_demo`): `[OK] drift=0.00 uncollected_guarantor_cover=0.00`.
  - `gitleaks detect --no-banner --redact --log-opts="main..HEAD"`: 0 leaks found (21 pre-existing findings on older `main` commits).
  - Frontend: `eslint` clean, `prettier` clean, `vite build` clean, `npm audit --audit-level=high` exit 0 (1 moderate `i18next` advisory); `vitest` failed locally under Node runtime lacking `--localstorage-file` (pre-existing, `frontend/` untouched).
  - PostgreSQL 16 verification: **PENDING** (Segment 1 Postgres CI/test setup is not yet on `main`; local machine has `/usr/lib/postgresql/17` installed).
- **Open questions / risks:**
  - Human decision needed on collected-fee destination (Options A–D in `docs/DECISIONS.md`; Option A recommended).
  - P0 next segment: guarantor cover is booked as cash without collection (`uncollected_guarantor_cover`); stranded early-premium pool (`60.00` in 3-member test) when the only late-tier member defaults.
  - Cash-before-fee case leaves `ob.fee_applied = 50.00` on a `PAID` obligation with `fee_collected = 0.00` (needs human decision if waiver rule wanted).
  - `AuditEvent` is used for `holdback.released` and `bonus.distributed` totals in `reconcile()` because no relational tables exist for them yet.
- **Next step:** Human pushes `fix/seg2-ledger-fee-integrity`, opens PR to `main`, verifies PostgreSQL CI once Segment 1 is merged, and decides on fee destination & P0 guarantor receivable flow.

## 2026-12-29 · Antigravity · feat/abeba-master-refinement
- **Issue:** Master implementation refinement (branched off `fix/seg2-ledger-fee-integrity`)
- **What changed (files):**
  - Data protection & assets: `.gitignore`, `.clineignore`, `.kilocodeignore` (ignore `/data/`, `/Data/`), `frontend/public/assets/{adey-abeba,mesob,equb-gathering,community-market}.jpg` (watermarked `pic_3.jpg` excluded), `backend/apps/core/management/commands/import_private_data.py` (`--dry-run` / `--commit-local`, production-blocked, idempotent, PII-free).
  - Backend models & migrations: `accounts/0003` (`User.Role` expanded for ops separation, `IdentityVerification`, `FaydaAuthState`), `groups/0004` (`GroupMessage`, `MessageReport`), `money/0005` (`Payment` normalized states/provider refs, `ProviderEvent`, `AnnualCommission`), `audit/0004` (`IncidentCase`, `EvidenceExport`, `ComplianceItem`).
  - Backend services & APIs: `services/{commission,providers,fayda,assistant,messages,ops}.py`, `services/groups.py` (`verify_lottery_draw`), `apps/{accounts,groups,money,core}/{views_extra,urls}.py`, `config/{settings,settings_test}.py` (32+ byte test key fixing JWT warnings), `backend/.env.example`.
  - Frontend: `lib/storage.ts`, safe `localStorage` in `i18n/index.ts` & `ThemeContext.tsx` (fixes Node `vitest` crash), `types/api.ts`, `App.tsx` (lazy routes), `components/{Layout,GroupMessagesPanel,SystemAdminPanels}.tsx`, `pages/{LandingPage,RulesAndRegulationsPage,AssistantPage,DashboardPage,ProfilePage,GroupWorkspacePage,AdminConsolePage}.tsx`.
  - Tests & docs: `backend/tests/test_master_features.py`, `docs/{POST_QUANTUM_READINESS,COMPLIANCE_REGISTER,DECISIONS,AGENT_LOG}.md`.
- **Checks run:** See final report below for exact `./scripts/check.sh` output (ruff, django check, migrations, pytest + coverage, bandit, pip-audit, eslint, prettier, vitest, tsc + vite build, npm audit; gitleaks has 21 pre-existing leaks on older `main` commits).
- **Open questions / risks:** Real credentials & approvals still needed for Telebirr, CBE Birr (or SantimPay), eBirr, Fayda eSignet, and Addis AI; PostgreSQL trigger verification pending live Postgres; image asset licensing tracked in `docs/COMPLIANCE_REGISTER.md`; legal review needed on regulatory role, PDPA 1321/2024, and 2% annual commission activation.
- **Next step:** Human reviews/merges `fix/seg2-ledger-fee-integrity` and `feat/abeba-master-refinement`, runs live Postgres tests, and supplies sandbox keys when ready.
