# Decision log
Record every choice that is not obvious from the spec. Newest first.

| Date | Decision | Reason | Decided by (human / agent) |
| --- | --- | --- | --- |
| 2026-12-03 | Enforce 18+ (`birth_date`) and verified email (`email_verified_at`) at group join / terms acceptance rather than blocking registration | Keeps phone-first onboarding fast while guaranteeing Charter compliance before anyone enters an Equb | agent |
| 2026-12-03 | Pot accounting convention: `PAYOUT = -gross`, `HOLDBACK = +holdback`, `PREMIUM = +premium`, `SETOFF = +setoff`, `RELEASE = -release`, `BONUS = -bonus` | Ensures `SUM(LedgerEntry.amount)` equals exact cash retained in the group pot and `Payout.net` equals `gross - premium - holdback - setoff` | agent |
| 2026-12-03 | Cash self-acknowledgement forbidden; organizer acknowledges member cash, another active member acknowledges organizer cash | Prevents single-actor cash fabrication without external payment gateway | agent |
| 2026-12-03 | Dispute resolution is admin-only (`role=admin`) with required reason | Prevents organizer/member conflict of interest and matches Charter admin role boundaries | agent |
| 2026-12-03 | Issue and rotate JWT refresh tokens strictly in `HttpOnly` cookie `abeba_refresh` (`SameSite=Lax`, path `/api/v1/auth/`) | Prevents XSS token theft while keeping short-lived access tokens in JSON responses | agent |
| 2026-11-10 | Django + DRF + PostgreSQL instead of MongoDB | Money ledger needs transactions and relations | human |
