# Enterprise Integrations & Connectors Guide

DPDP Ready supports 14 modular connector providers via `/api/enterprise/connectors`:

| Category | Providers |
| :--- | :--- |
| **File & Schema** | `CSV_EXCEL`, `SQL_SCHEMA` |
| **APIs & Events** | `REST_API`, `WEBHOOK_RECEIVER` |
| **Productivity & Identity** | `GOOGLE_WORKSPACE`, `MICROSOFT_365` |
| **CRM & Commerce** | `ZOHO_CRM`, `SALESFORCE`, `HUBSPOT`, `RAZORPAY`, `SHOPIFY` |
| **Notifications** | `SLACK`, `MICROSOFT_TEAMS`, `EMAIL_SMTP` |

## Security & Data Minimization Controls
1. **Encrypted Credential Storage**: OAuth tokens, API keys, and webhook secrets are encrypted at rest with AES-256-GCM (`ConnectorCredential.payload_encrypted`).
2. **Least-Privilege Scopes**: Connectors store explicit read-only metadata scopes (`read:metadata`) by default.
3. **Minimization Config**: Every connector enforces `{ "mask_samples": true, "store_raw_pii": false }`.
4. **Inbound Webhooks & SCIM**: Outbound webhooks are signed with HMAC-SHA256; SCIM 2.0 (`/api/scim/v2/Users`) authenticates via scoped SHA-256-hashed `dpdp_live_*` Bearer API keys.
