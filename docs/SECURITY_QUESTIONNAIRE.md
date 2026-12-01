# Enterprise Security Questionnaire Responses — DPDP Ready

| Domain | Question | Response |
| :--- | :--- | :--- |
| **Multi-Tenancy** | How is customer data isolated? | Mandatory `company_id` scoping enforced server-side from verified NextAuth JWT / internal `X-Scanner-Api-Key` headers; dedicated schema/DB isolation supported for Enterprise tier. |
| **Encryption** | Is data encrypted at rest and in transit? | Yes. Uploaded artifacts (`DPDPENC1`) and sensitive columns (`enc:v1:...`) use AES-256-GCM; TLS 1.2+ is enforced at ingress. |
| **Raw PII** | Does the scanner store raw Aadhaar/PAN/phone values? | No. Only masked previews and SHA-256 hashes are stored; `DELETE_ARTIFACTS_AFTER_SCAN=true` purges raw uploads immediately after scan completion. |
| **Access Control** | What RBAC and MFA controls exist? | 8 enterprise roles + custom role definitions, RFC 6238 TOTP MFA, scoped API keys, and rate limiting. |
| **Certifications** | Do you claim SOC 2 / ISO 27001 / DPDP certification? | No. DPDP Ready provides technical controls and audit-ready evidence; formal certification requires independent external audit. |
