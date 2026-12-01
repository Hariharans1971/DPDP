# Authorized Subprocessors — DPDP Ready (Trident Solutions)

| Subprocessor | Purpose | Data Residency Options | Controls |
| :--- | :--- | :--- | :--- |
| **Cloud Infrastructure (AWS / Render / Railway)** | Compute, managed PostgreSQL 16, Redis, encrypted S3 storage | `ap-south-1` (Mumbai) or client-selected region | KMS encryption, private VPC |
| **Payment Gateways (Razorpay / Stripe)** | Subscription billing & GST invoicing | India (Razorpay) / Global (Stripe) | PCI-DSS compliant, HMAC webhooks |
| **Sentry (Optional Error Tracking)** | Application exception telemetry | US / EU (or self-hosted) | `before_send` PII scrubbing |
| **OpenAI-Compatible LLM (Optional AI Assistant)** | Draft policy & remediation text | Configurable (`AI_ENABLED=false` supported) | Strict `sanitize_for_llm` masking |
