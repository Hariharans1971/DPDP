# Commercial Billing & Entitlements — Trident Solutions

DPDP Ready includes a multi-currency commercial SaaS billing foundation via `/api/billing` and `BillingService`:

## Plan Tiers

| Tier | Monthly (INR) | Monthly (USD) | Users | Data Sources | Scans/Mo | Key Capabilities |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Starter** | ₹4,999 | \$79 | 5 | 10 | 50 | Core PII discovery, readiness score, EN/TA drafts |
| **Growth** | ₹14,999 | \$229 | 25 | 50 | 300 | Data residency selection, 8 integrations, compliance ops |
| **Business** | ₹39,999 | \$599 | 100 | 250 | 2,000 | SSO/SCIM, 25 integrations, workflow approvals |
| **Enterprise** | ₹99,999 | \$1,499 | Unlimited (10k) | 5,000 | 50,000 | Dedicated schema/DB isolation, custom entitlements, SLA |

## Payment Providers & GST
- **India (`RAZORPAY`)**: Invoices generated in INR with **18% GST** (`gst_rate_pct: 18`) and optional customer `gstin_customer` field.
- **Global (`STRIPE`)**: Invoices generated in USD (`gst_rate_pct: 0`).
- **Webhook Security**: Payment provider webhooks are verified via constant-time HMAC-SHA256 (`verifyPaymentWebhookSignature`).
- **Enterprise Overrides**: Trident `SUPER_ADMIN` can override any feature limit or flag per tenant via `PATCH /api/admin/tenants` (auditable in `compliance_audit_logs`).
