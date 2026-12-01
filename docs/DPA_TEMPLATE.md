# Draft Data Processing Agreement (DPA) Template — Trident Solutions

> **Disclaimer:** This document is a draft template for internal review. Please obtain final legal review before execution with clients.

**Parties**: Client Organization ("Data Fiduciary") and **Trident Solutions** ("Data Processor" / Platform Operator for DPDP Ready).

1. **Subject Matter & Purpose**: Provision of DPDP Ready SaaS compliance readiness, metadata discovery, and privacy operations tooling.
2. **Data Minimization**: Processor is engineered to process metadata, masked previews, and cryptographic SHA-256 hashes; Client agrees not to intentionally upload unmasked raw personal datasets beyond temporary discovery scans configured with `DELETE_ARTIFACTS_AFTER_SCAN=true`.
3. **Security Measures**: AES-256-GCM encryption at rest, TLS 1.2+ in transit, strict `company_id` tenant isolation, RBAC, MFA, and immutable audit logs.
4. **Subprocessors**: Listed in [docs/SUBPROCESSORS.md](./SUBPROCESSORS.md).
5. **Data Principal Rights & Breach Notification**: Processor supports Section 12 erasure (`/api/data-principals/erase`) and notifies Data Fiduciary of confirmed security incidents without undue delay per agreed SLA.
6. **Deletion on Termination**: Upon contract termination, tenant data and encrypted artifacts are securely deleted per retention schedule.
