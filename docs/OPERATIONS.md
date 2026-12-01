# Operations & Observability Guide — DPDP Ready

## 1. Structured JSON Logging
- Set `LOG_FORMAT=json` (automatic when `ENVIRONMENT=production` or `NODE_ENV=production`).
- All logs pass through `PiiRedactionFilter` (`scanner`/`worker`) or `safeLogger` (`web`), redacting Aadhaar, PAN, emails, phones, and bearer/API keys.

## 2. Prometheus Metrics & Grafana Dashboards
- **Web Metrics**: `GET /api/metrics` (`dpdp_web_up`, `dpdp_web_process_resident_memory_bytes`, `dpdp_web_uptime_seconds`)
- **Scanner Metrics**: `GET /metrics` (`dpdp_scanner_up`, `dpdp_scanner_http_requests_total`, `dpdp_scanner_http_5xx_total`, `dpdp_scanner_http_latency_seconds_sum`, `dpdp_scans_completed_total`, `dpdp_scans_failed_total`)
- **Configs**:
  - Prometheus scrape config: [ops/prometheus/prometheus.yml](../ops/prometheus/prometheus.yml)
  - Grafana dashboard JSON: [ops/grafana/dashboards/dpdp-ready-overview.json](../ops/grafana/dashboards/dpdp-ready-overview.json)

## 3. Error Tracking (Sentry-Compatible)
- Configure `SENTRY_DSN`, `NEXT_PUBLIC_SENTRY_DSN`, `SENTRY_ENVIRONMENT`, `SENTRY_RELEASE`, and `SENTRY_TRACES_SAMPLE_RATE`.
- Both `scanner/app/core/telemetry.py` (`_before_send`) and `web/src/lib/error-tracking.ts` scrub PII, cookies, and `X-Scanner-Api-Key` headers before transmitting error envelopes.

## 4. Key Operational KPIs
- Active tenants (`TRIAL`, `ACTIVE`, `SUSPENDED`)
- Scan job throughput (`QUEUED` -> `RUNNING` -> `COMPLETED` / `FAILED`)
- Personal-data fields detected & sensitivity breakdown
- Open DSR SLA compliance & breach response timelines
- API error rate (`5xx` ratio) and PostgreSQL connection pool utilization
