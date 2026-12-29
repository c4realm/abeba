# Regulatory & Compliance Register — Abeba Equb

> **Notice:** Items marked `legal_review_required` must be reviewed by qualified Ethiopian legal
> counsel before launching real-money collections or payouts.

| Requirement | Source | Applicability | Owner | Status | Evidence | Review Date | Next Action |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Confirm platform regulatory role (software provider vs payment intermediary vs fund custodian) | National Payment System Proclamation & NBE Directives | legal_review_required | Founders / Legal Counsel | pending | — | 2026-12-29 | Obtain written legal opinion before enabling real-money flows |
| Merchant & sandbox agreements (Telebirr, CBE Birr / gateway, eBirr) | Provider Developer & Merchant Agreements | confirmed | Operations / Business | pending | Adapter boundaries implemented (`services/providers.py`) | 2026-12-29 | Apply for official sandbox/merchant credentials; keep production disabled |
| Data minimization, lawful basis, consent separation & retention schedule | Personal Data Protection Proclamation No. 1321/2024 | legal_review_required | Security / Legal Counsel | in_progress | Minimal Fayda claim storage; separate terms vs identity consent | 2026-12-29 | Complete formal DPIA & retention schedule review |
| Fayda eSignet relying-party onboarding & approved claims scope | National ID Program (Fayda) Partner Portal | legal_review_required | Product / Legal Counsel | pending | OIDC PKCE S256 boundary (`services/fayda.py`) | 2026-12-29 | Complete organizational partner portal registration |
| Transparent pricing disclosure & informed consent for 2% annual platform commission | Consumer Financial Protection Principles | legal_review_required | Product / Legal Counsel | in_progress | Separated from 2% early premium; feature-flagged off by default | 2026-12-29 | Approve final fee wording before enabling `PLATFORM_ANNUAL_COMMISSION_ENABLED` |
| Corporate merchant settlement accounts (no personal bank accounts) | Internal Financial Control & NBE Governance | confirmed | Finance / Founders | pending | — | 2026-12-29 | Open audited business settlement account prior to launch |
| Image asset licensing verification (`Pictures/` -> `frontend/public/assets/`) | Copyright / Third-party Licensing | confirmed | Product / Design | pending | Watermarked `pic_3.jpg` excluded | 2026-12-29 | Verify ownership/licenses for `adey-abeba.jpg`, `mesob.jpg`, `equb-gathering.jpg` |
