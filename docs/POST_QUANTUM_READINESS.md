# Post-Quantum Cryptography Readiness Assessment — Abeba Equb

> **Honest status:** Abeba does **not** claim to be fully quantum-resistant today. SHA-256 hashing and
> hash-chained audit logs provide strong classical integrity, not post-quantum key establishment or
> signatures. This document outlines a realistic, standards-based migration roadmap aligned with
> **NIST FIPS 203 (ML-KEM)**, **FIPS 204 (ML-DSA)**, and **FIPS 205 (SLH-DSA)**.

## 1. Current Cryptographic Inventory

| Layer | Current Mechanism | Quantum Risk | Notes |
| --- | --- | --- | --- |
| Transport (TLS) | Managed HTTPS on Render / Vercel (classical TLS 1.3 ECDHE + ECDSA/RSA) | Harvest-now, decrypt-later | Upgrade automatically as hosting providers enable hybrid `X25519MLKEM768` |
| Passwords | `BCryptSHA256PasswordHasher` (PBKDF2 fallback) | Low (symmetric/hash-based; resistant to Shor) | Keep strong work factors |
| JWT Auth | HS256 (`simplejwt`) symmetric HMAC | Low-to-moderate (symmetric 256-bit key recommended) | Ensure `SECRET_KEY >= 32 bytes` in all environments |
| Group Terms & Audit Chain | SHA-256 canonical JSON hash chain | Low (hash preimage/collision still strong at 128-bit PQ margin) | Add periodic external hash anchoring (optional future ML-DSA/SLH-DSA signatures) |
| Database Encryption at Rest | Managed provider AES-256 (PostgreSQL / Neon) | Low (symmetric AES-256 remains strong against Grover) | Local dev SQLite is unencrypted — never store production PII locally |
| Secrets & Key Storage | Environment variables (`.env`, Render secrets) | Operational risk | Move to a dedicated KMS/secrets manager with rotation before production |

## 2. Where NIST Post-Quantum Standards Actually Apply

- **FIPS 203 (ML-KEM):** Hybrid key establishment for TLS 1.3 (`X25519MLKEM768`) and encrypted backup envelopes. Rely on OpenSSL 3.5+/hosting-provider TLS rather than custom code.
- **FIPS 204 (ML-DSA):** Signing external audit-chain anchors, evidence manifests (`EvidenceExport.manifest_hash`), and frozen `GroupTerms` bundles so non-repudiation survives long term.
- **FIPS 205 (SLH-DSA):** Conservative hash-based signatures for rare, long-lived root artifacts (e.g., annual archive anchors) where signature size is less important than minimal math assumptions.

## 3. Practical Migration Roadmap

1. **Now (no new risky deps):** Enforce `SECRET_KEY >= 32` bytes, TLS 1.3 everywhere, zero plaintext secrets, and periodic external anchoring of `AuditEvent` head hashes.
2. **Pre-production:** Verify Render/Vercel/PostgreSQL provider roadmaps for hybrid PQ TLS (`X25519MLKEM768`) and KMS-backed envelope encryption.
3. **Post-maturity (when Python/OpenSSL bindings stabilize in FIPS-validated builds):** Sign `EvidenceExport` manifests and daily `AuditEvent` anchors using a maintained `ML-DSA` library in a hybrid scheme (Ed25519 + ML-DSA), keeping full backwards verification for legacy records.

## 4. Explicit Non-Goals
- No homemade cryptographic algorithms.
- No unreviewed experimental dependencies added purely for marketing claims.
- No breaking changes to existing authentication, payment webhooks, or immutable audit history.
