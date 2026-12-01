# Privacy & Data Minimization Architecture — DPDP Ready

> **Notice:** DPDP Ready provides compliance-readiness tooling and operational workflows. It does not constitute legal advice or guarantee compliance certification under the DPDP Act, 2023.

## 1. Privacy-by-Design Principles

1. **Zero Raw Personal-Data Storage**: Discovery scanners extract field metadata, masked previews (`XXXX XXXX 0123`), and deterministic SHA-256 digests (`sample_value_hash`). Raw sample values are never persisted in findings or logs.
2. **Encryption at Rest**: Uploaded artifacts (`DPDPENC1`), connector credentials, MFA TOTP secrets, webhook signing secrets, and sensitive operational fields (`enc:v1:...`) are encrypted using **AES-256-GCM**.
3. **LLM / AI Privacy Firewall**: When the optional AI assistant is enabled, prompts are scrubbed via `sanitize_for_llm` / `sanitizeForLlm` prior to transmission and storage. The platform operates fully with `AI_ENABLED=false` or without external API keys.
4. **Data Retention & Erasure (DPDP Section 12)**:
   - `DELETE_ARTIFACTS_AFTER_SCAN=true` removes uploaded scan artifacts immediately after scan completion via zero-fill overwrite + `fsync` + unlink.
   - Scheduled Celery purge (`tasks.purge_expired_scan_artifacts`) and `POST /api/retention/purge` enforce `SCAN_ARTIFACT_RETENTION_DAYS` and `AI_LOG_RETENTION_DAYS`.
   - `POST /api/data-principals/erase` anonymizes matching consent and DSR records by hashed email/phone and records an immutable audit event.
