# Decision log
Record every choice that is not obvious from the spec. Newest first.

| Date | Decision | Reason | Decided by (human / agent) |
| --- | --- | --- | --- |
| 2026-12-14 | Implement `payout_model="lottery"` using deterministic SHA-256 Fisher-Yates shuffle seeded at `lock_group` and expose `GET /api/v1/schema/` without extra packages | Satisfies Charter lottery-order rule with auditable seed replay and keeps `requirements.txt` free of unreviewed dependencies | agent |
| 2026-12-14 | Enforce append-only ledger/audit at PostgreSQL trigger level (`abeba_forbid_mutation()`) in addition to Django `AppendOnlyModel` | Protects financial and audit rows against raw SQL updates/deletes in Postgres while remaining SQLite-compatible for local unit tests | agent |
| 2026-12-14 | Defer `Membership.Status.REPLACED` mid-cycle replacement/refund endpoint | Charter lifecycle locks roster before start; mid-cycle replacement requires explicit settlement rules and can be added in a dedicated issue if needed | agent |
| 2026-12-03 | Enforce 18+ (`birth_date`) and verified email (`email_verified_at`) at group join / terms acceptance rather than blocking registration | Keeps phone-first onboarding fast while guaranteeing Charter compliance before anyone enters an Equb | agent |
| 2026-12-03 | Pot accounting convention: `PAYOUT = -gross`, `HOLDBACK = +holdback`, `PREMIUM = +premium`, `SETOFF = +setoff`, `RELEASE = -release`, `BONUS = -bonus` | Ensures `SUM(LedgerEntry.amount)` equals exact cash retained in the group pot and `Payout.net` equals `gross - premium - holdback - setoff` | agent |
| 2026-12-03 | Cash self-acknowledgement forbidden; organizer acknowledges member cash, another active member acknowledges organizer cash | Prevents single-actor cash fabrication without external payment gateway | agent |
| 2026-12-03 | Dispute resolution is admin-only (`role=admin`) with required reason | Prevents organizer/member conflict of interest and matches Charter admin role boundaries | agent |
| 2026-12-03 | Issue and rotate JWT refresh tokens strictly in `HttpOnly` cookie `abeba_refresh` (`SameSite=Lax`, path `/api/v1/auth/`) | Prevents XSS token theft while keeping short-lived access tokens in JSON responses | agent |
| 2026-11-10 | Django + DRF + PostgreSQL instead of MongoDB | Money ledger needs transactions and relations | human |
