-- Enterprise SaaS Foundation Migration (idempotent)
-- Adds 8-role RBAC + legacy aliases, tenant lifecycle, MFA/lockout, API keys, webhooks,
-- connectors, processor/risk/control registers, workflow engine, billing/plans,
-- support tickets, and feature flags.

ALTER TYPE "UserRole" ADD VALUE IF NOT EXISTS 'SUPER_ADMIN';
ALTER TYPE "UserRole" ADD VALUE IF NOT EXISTS 'TENANT_OWNER';
ALTER TYPE "UserRole" ADD VALUE IF NOT EXISTS 'TENANT_ADMIN';
ALTER TYPE "UserRole" ADD VALUE IF NOT EXISTS 'COMPLIANCE_MANAGER';
ALTER TYPE "UserRole" ADD VALUE IF NOT EXISTS 'DPO';
ALTER TYPE "UserRole" ADD VALUE IF NOT EXISTS 'IT_ADMIN';
ALTER TYPE "UserRole" ADD VALUE IF NOT EXISTS 'AUDITOR';

DO $$ BEGIN CREATE TYPE "TenantStatus" AS ENUM ('TRIAL', 'ACTIVE', 'SUSPENDED', 'CHURNED', 'ARCHIVED'); EXCEPTION WHEN duplicate_object THEN NULL; END $$;
DO $$ BEGIN CREATE TYPE "IsolationMode" AS ENUM ('SHARED', 'DEDICATED_SCHEMA', 'DEDICATED_DB'); EXCEPTION WHEN duplicate_object THEN NULL; END $$;
DO $$ BEGIN CREATE TYPE "PlanTier" AS ENUM ('STARTER', 'GROWTH', 'BUSINESS', 'ENTERPRISE'); EXCEPTION WHEN duplicate_object THEN NULL; END $$;
DO $$ BEGIN CREATE TYPE "SubscriptionStatus" AS ENUM ('TRIAL', 'ACTIVE', 'PAST_DUE', 'CANCELLED', 'EXPIRED', 'SUSPENDED'); EXCEPTION WHEN duplicate_object THEN NULL; END $$;
DO $$ BEGIN CREATE TYPE "ConnectorStatus" AS ENUM ('CONNECTED', 'DEGRADED', 'DISCONNECTED', 'ERROR'); EXCEPTION WHEN duplicate_object THEN NULL; END $$;
DO $$ BEGIN CREATE TYPE "WorkflowStatus" AS ENUM ('PENDING', 'IN_PROGRESS', 'APPROVED', 'REJECTED', 'ESCALATED', 'CANCELLED'); EXCEPTION WHEN duplicate_object THEN NULL; END $$;
DO $$ BEGIN CREATE TYPE "TicketStatus" AS ENUM ('OPEN', 'IN_PROGRESS', 'WAITING_ON_CLIENT', 'RESOLVED', 'CLOSED'); EXCEPTION WHEN duplicate_object THEN NULL; END $$;

ALTER TABLE "companies"
  ADD COLUMN IF NOT EXISTS "tenant_status" "TenantStatus" NOT NULL DEFAULT 'ACTIVE',
  ADD COLUMN IF NOT EXISTS "data_residency" TEXT NOT NULL DEFAULT 'IN',
  ADD COLUMN IF NOT EXISTS "isolation_mode" "IsolationMode" NOT NULL DEFAULT 'SHARED',
  ADD COLUMN IF NOT EXISTS "plan_tier" "PlanTier" NOT NULL DEFAULT 'STARTER',
  ADD COLUMN IF NOT EXISTS "trial_ends_at" TIMESTAMP(3),
  ADD COLUMN IF NOT EXISTS "sso_enforced" BOOLEAN NOT NULL DEFAULT false,
  ADD COLUMN IF NOT EXISTS "custom_domain" TEXT,
  ADD COLUMN IF NOT EXISTS "allowed_ip_cidrs" JSONB,
  ADD COLUMN IF NOT EXISTS "created_by" UUID,
  ADD COLUMN IF NOT EXISTS "updated_by" UUID;

CREATE INDEX IF NOT EXISTS "companies_tenant_status_idx" ON "companies"("tenant_status");
CREATE INDEX IF NOT EXISTS "companies_plan_tier_idx" ON "companies"("plan_tier");

ALTER TABLE "users"
  ADD COLUMN IF NOT EXISTS "mfa_enabled" BOOLEAN NOT NULL DEFAULT false,
  ADD COLUMN IF NOT EXISTS "mfa_secret_encrypted" TEXT,
  ADD COLUMN IF NOT EXISTS "failed_login_attempts" INTEGER NOT NULL DEFAULT 0,
  ADD COLUMN IF NOT EXISTS "locked_until" TIMESTAMP(3),
  ADD COLUMN IF NOT EXISTS "last_login_at" TIMESTAMP(3),
  ADD COLUMN IF NOT EXISTS "scim_external_id" TEXT,
  ADD COLUMN IF NOT EXISTS "is_active" BOOLEAN NOT NULL DEFAULT true;

CREATE TABLE IF NOT EXISTS "business_units" (
  "id" UUID NOT NULL,
  "company_id" UUID NOT NULL,
  "name" TEXT NOT NULL,
  "code" TEXT,
  "head_email" TEXT,
  "created_at" TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP,
  "updated_at" TIMESTAMP(3) NOT NULL,
  CONSTRAINT "business_units_pkey" PRIMARY KEY ("id"),
  CONSTRAINT "business_units_company_id_fkey" FOREIGN KEY ("company_id") REFERENCES "companies"("id") ON DELETE CASCADE ON UPDATE CASCADE
);
CREATE UNIQUE INDEX IF NOT EXISTS "business_units_company_id_name_key" ON "business_units"("company_id", "name");
CREATE INDEX IF NOT EXISTS "business_units_company_id_idx" ON "business_units"("company_id");

CREATE TABLE IF NOT EXISTS "locations" (
  "id" UUID NOT NULL,
  "company_id" UUID NOT NULL,
  "name" TEXT NOT NULL,
  "country" TEXT NOT NULL DEFAULT 'IN',
  "state" TEXT,
  "city" TEXT,
  "data_region" TEXT NOT NULL DEFAULT 'ap-south-1',
  "created_at" TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP,
  "updated_at" TIMESTAMP(3) NOT NULL,
  CONSTRAINT "locations_pkey" PRIMARY KEY ("id"),
  CONSTRAINT "locations_company_id_fkey" FOREIGN KEY ("company_id") REFERENCES "companies"("id") ON DELETE CASCADE ON UPDATE CASCADE
);
CREATE INDEX IF NOT EXISTS "locations_company_id_idx" ON "locations"("company_id");

CREATE TABLE IF NOT EXISTS "role_definitions" (
  "id" UUID NOT NULL,
  "company_id" UUID NOT NULL,
  "name" TEXT NOT NULL,
  "description" TEXT,
  "permissions" JSONB NOT NULL,
  "is_system" BOOLEAN NOT NULL DEFAULT false,
  "created_at" TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP,
  "updated_at" TIMESTAMP(3) NOT NULL,
  CONSTRAINT "role_definitions_pkey" PRIMARY KEY ("id"),
  CONSTRAINT "role_definitions_company_id_fkey" FOREIGN KEY ("company_id") REFERENCES "companies"("id") ON DELETE CASCADE ON UPDATE CASCADE
);
CREATE UNIQUE INDEX IF NOT EXISTS "role_definitions_company_id_name_key" ON "role_definitions"("company_id", "name");
CREATE INDEX IF NOT EXISTS "role_definitions_company_id_idx" ON "role_definitions"("company_id");

CREATE TABLE IF NOT EXISTS "user_sessions" (
  "id" UUID NOT NULL,
  "company_id" UUID NOT NULL,
  "user_id" UUID NOT NULL,
  "token_jti" TEXT NOT NULL,
  "ip_address" TEXT,
  "user_agent" TEXT,
  "revoked_at" TIMESTAMP(3),
  "expires_at" TIMESTAMP(3) NOT NULL,
  "created_at" TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT "user_sessions_pkey" PRIMARY KEY ("id"),
  CONSTRAINT "user_sessions_company_id_fkey" FOREIGN KEY ("company_id") REFERENCES "companies"("id") ON DELETE CASCADE ON UPDATE CASCADE,
  CONSTRAINT "user_sessions_user_id_fkey" FOREIGN KEY ("user_id") REFERENCES "users"("id") ON DELETE CASCADE ON UPDATE CASCADE
);
CREATE UNIQUE INDEX IF NOT EXISTS "user_sessions_token_jti_key" ON "user_sessions"("token_jti");
CREATE INDEX IF NOT EXISTS "user_sessions_company_id_user_id_idx" ON "user_sessions"("company_id", "user_id");

CREATE TABLE IF NOT EXISTS "api_keys" (
  "id" UUID NOT NULL,
  "company_id" UUID NOT NULL,
  "user_id" UUID,
  "name" TEXT NOT NULL,
  "key_prefix" TEXT NOT NULL,
  "key_hash" TEXT NOT NULL,
  "scopes" JSONB NOT NULL,
  "last_used_at" TIMESTAMP(3),
  "expires_at" TIMESTAMP(3),
  "revoked_at" TIMESTAMP(3),
  "created_at" TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT "api_keys_pkey" PRIMARY KEY ("id"),
  CONSTRAINT "api_keys_company_id_fkey" FOREIGN KEY ("company_id") REFERENCES "companies"("id") ON DELETE CASCADE ON UPDATE CASCADE,
  CONSTRAINT "api_keys_user_id_fkey" FOREIGN KEY ("user_id") REFERENCES "users"("id") ON DELETE SET NULL ON UPDATE CASCADE
);
CREATE UNIQUE INDEX IF NOT EXISTS "api_keys_key_hash_key" ON "api_keys"("key_hash");
CREATE INDEX IF NOT EXISTS "api_keys_company_id_idx" ON "api_keys"("company_id");

CREATE TABLE IF NOT EXISTS "webhook_endpoints" (
  "id" UUID NOT NULL,
  "company_id" UUID NOT NULL,
  "url" TEXT NOT NULL,
  "secret_encrypted" TEXT NOT NULL,
  "events" JSONB NOT NULL,
  "is_active" BOOLEAN NOT NULL DEFAULT true,
  "last_delivery_at" TIMESTAMP(3),
  "created_at" TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP,
  "updated_at" TIMESTAMP(3) NOT NULL,
  CONSTRAINT "webhook_endpoints_pkey" PRIMARY KEY ("id"),
  CONSTRAINT "webhook_endpoints_company_id_fkey" FOREIGN KEY ("company_id") REFERENCES "companies"("id") ON DELETE CASCADE ON UPDATE CASCADE
);
CREATE INDEX IF NOT EXISTS "webhook_endpoints_company_id_idx" ON "webhook_endpoints"("company_id");

CREATE TABLE IF NOT EXISTS "connectors" (
  "id" UUID NOT NULL,
  "company_id" UUID NOT NULL,
  "provider" TEXT NOT NULL,
  "name" TEXT NOT NULL,
  "status" "ConnectorStatus" NOT NULL DEFAULT 'CONNECTED',
  "sync_cron" TEXT,
  "scopes" JSONB,
  "minimization_cfg" JSONB,
  "last_sync_at" TIMESTAMP(3),
  "last_error" TEXT,
  "created_at" TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP,
  "updated_at" TIMESTAMP(3) NOT NULL,
  CONSTRAINT "connectors_pkey" PRIMARY KEY ("id"),
  CONSTRAINT "connectors_company_id_fkey" FOREIGN KEY ("company_id") REFERENCES "companies"("id") ON DELETE CASCADE ON UPDATE CASCADE
);
CREATE INDEX IF NOT EXISTS "connectors_company_id_idx" ON "connectors"("company_id");

CREATE TABLE IF NOT EXISTS "connector_credentials" (
  "id" UUID NOT NULL,
  "connector_id" UUID NOT NULL,
  "company_id" UUID NOT NULL,
  "auth_type" TEXT NOT NULL,
  "payload_encrypted" TEXT NOT NULL,
  "expires_at" TIMESTAMP(3),
  "created_at" TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP,
  "updated_at" TIMESTAMP(3) NOT NULL,
  CONSTRAINT "connector_credentials_pkey" PRIMARY KEY ("id"),
  CONSTRAINT "connector_credentials_connector_id_fkey" FOREIGN KEY ("connector_id") REFERENCES "connectors"("id") ON DELETE CASCADE ON UPDATE CASCADE
);
CREATE INDEX IF NOT EXISTS "connector_credentials_company_id_idx" ON "connector_credentials"("company_id");
CREATE INDEX IF NOT EXISTS "connector_credentials_connector_id_idx" ON "connector_credentials"("connector_id");

CREATE TABLE IF NOT EXISTS "third_party_processors" (
  "id" UUID NOT NULL,
  "company_id" UUID NOT NULL,
  "name" TEXT NOT NULL,
  "purpose" TEXT NOT NULL,
  "data_categories" JSONB NOT NULL,
  "location" TEXT NOT NULL DEFAULT 'IN',
  "dpa_signed" BOOLEAN NOT NULL DEFAULT false,
  "risk_rating" TEXT NOT NULL DEFAULT 'MEDIUM',
  "contact_email" TEXT,
  "review_due_at" TIMESTAMP(3),
  "created_at" TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP,
  "updated_at" TIMESTAMP(3) NOT NULL,
  CONSTRAINT "third_party_processors_pkey" PRIMARY KEY ("id"),
  CONSTRAINT "third_party_processors_company_id_fkey" FOREIGN KEY ("company_id") REFERENCES "companies"("id") ON DELETE CASCADE ON UPDATE CASCADE
);
CREATE INDEX IF NOT EXISTS "third_party_processors_company_id_idx" ON "third_party_processors"("company_id");

CREATE TABLE IF NOT EXISTS "risk_register_items" (
  "id" UUID NOT NULL,
  "company_id" UUID NOT NULL,
  "title" TEXT NOT NULL,
  "category" TEXT NOT NULL,
  "likelihood" INTEGER NOT NULL DEFAULT 3,
  "impact" INTEGER NOT NULL DEFAULT 3,
  "residual_score" INTEGER NOT NULL DEFAULT 9,
  "status" TEXT NOT NULL DEFAULT 'OPEN',
  "mitigation_plan" TEXT,
  "owner_email" TEXT,
  "created_at" TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP,
  "updated_at" TIMESTAMP(3) NOT NULL,
  CONSTRAINT "risk_register_items_pkey" PRIMARY KEY ("id"),
  CONSTRAINT "risk_register_items_company_id_fkey" FOREIGN KEY ("company_id") REFERENCES "companies"("id") ON DELETE CASCADE ON UPDATE CASCADE
);
CREATE INDEX IF NOT EXISTS "risk_register_items_company_id_idx" ON "risk_register_items"("company_id");

CREATE TABLE IF NOT EXISTS "control_items" (
  "id" UUID NOT NULL,
  "company_id" UUID NOT NULL,
  "code" TEXT NOT NULL,
  "title" TEXT NOT NULL,
  "framework" TEXT NOT NULL DEFAULT 'DPDP_2023',
  "status" TEXT NOT NULL DEFAULT 'IMPLEMENTED',
  "owner_email" TEXT,
  "created_at" TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP,
  "updated_at" TIMESTAMP(3) NOT NULL,
  CONSTRAINT "control_items_pkey" PRIMARY KEY ("id"),
  CONSTRAINT "control_items_company_id_fkey" FOREIGN KEY ("company_id") REFERENCES "companies"("id") ON DELETE CASCADE ON UPDATE CASCADE
);
CREATE UNIQUE INDEX IF NOT EXISTS "control_items_company_id_code_key" ON "control_items"("company_id", "code");
CREATE INDEX IF NOT EXISTS "control_items_company_id_idx" ON "control_items"("company_id");

CREATE TABLE IF NOT EXISTS "control_evidence" (
  "id" UUID NOT NULL,
  "company_id" UUID NOT NULL,
  "control_id" UUID NOT NULL,
  "title" TEXT NOT NULL,
  "artifact_ref" TEXT,
  "verified_by" UUID,
  "verified_at" TIMESTAMP(3),
  "created_at" TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT "control_evidence_pkey" PRIMARY KEY ("id"),
  CONSTRAINT "control_evidence_control_id_fkey" FOREIGN KEY ("control_id") REFERENCES "control_items"("id") ON DELETE CASCADE ON UPDATE CASCADE
);
CREATE INDEX IF NOT EXISTS "control_evidence_company_id_idx" ON "control_evidence"("company_id");
CREATE INDEX IF NOT EXISTS "control_evidence_control_id_idx" ON "control_evidence"("control_id");

CREATE TABLE IF NOT EXISTS "workflow_definitions" (
  "id" UUID NOT NULL,
  "company_id" UUID NOT NULL,
  "name" TEXT NOT NULL,
  "trigger" TEXT NOT NULL,
  "steps" JSONB NOT NULL,
  "sla_hours" INTEGER NOT NULL DEFAULT 48,
  "is_active" BOOLEAN NOT NULL DEFAULT true,
  "created_at" TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP,
  "updated_at" TIMESTAMP(3) NOT NULL,
  CONSTRAINT "workflow_definitions_pkey" PRIMARY KEY ("id"),
  CONSTRAINT "workflow_definitions_company_id_fkey" FOREIGN KEY ("company_id") REFERENCES "companies"("id") ON DELETE CASCADE ON UPDATE CASCADE
);
CREATE INDEX IF NOT EXISTS "workflow_definitions_company_id_idx" ON "workflow_definitions"("company_id");

CREATE TABLE IF NOT EXISTS "workflow_instances" (
  "id" UUID NOT NULL,
  "company_id" UUID NOT NULL,
  "definition_id" UUID NOT NULL,
  "entity_type" TEXT NOT NULL,
  "entity_id" TEXT NOT NULL,
  "current_step" INTEGER NOT NULL DEFAULT 0,
  "status" "WorkflowStatus" NOT NULL DEFAULT 'PENDING',
  "due_at" TIMESTAMP(3),
  "step_history" JSONB,
  "created_at" TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP,
  "updated_at" TIMESTAMP(3) NOT NULL,
  CONSTRAINT "workflow_instances_pkey" PRIMARY KEY ("id"),
  CONSTRAINT "workflow_instances_company_id_fkey" FOREIGN KEY ("company_id") REFERENCES "companies"("id") ON DELETE CASCADE ON UPDATE CASCADE,
  CONSTRAINT "workflow_instances_definition_id_fkey" FOREIGN KEY ("definition_id") REFERENCES "workflow_definitions"("id") ON DELETE CASCADE ON UPDATE CASCADE
);
CREATE INDEX IF NOT EXISTS "workflow_instances_company_id_status_idx" ON "workflow_instances"("company_id", "status");

CREATE TABLE IF NOT EXISTS "plans" (
  "id" UUID NOT NULL,
  "tier" "PlanTier" NOT NULL,
  "name" TEXT NOT NULL,
  "monthly_price_inr" INTEGER NOT NULL,
  "monthly_price_usd" INTEGER NOT NULL,
  "entitlements" JSONB NOT NULL,
  "is_active" BOOLEAN NOT NULL DEFAULT true,
  "created_at" TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP,
  "updated_at" TIMESTAMP(3) NOT NULL,
  CONSTRAINT "plans_pkey" PRIMARY KEY ("id")
);
CREATE UNIQUE INDEX IF NOT EXISTS "plans_tier_key" ON "plans"("tier");

CREATE TABLE IF NOT EXISTS "subscriptions" (
  "id" UUID NOT NULL,
  "company_id" UUID NOT NULL,
  "plan_id" UUID NOT NULL,
  "status" "SubscriptionStatus" NOT NULL DEFAULT 'TRIAL',
  "provider" TEXT NOT NULL DEFAULT 'RAZORPAY',
  "external_sub_id" TEXT,
  "current_period_start" TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP,
  "current_period_end" TIMESTAMP(3) NOT NULL,
  "cancel_at_period_end" BOOLEAN NOT NULL DEFAULT false,
  "created_at" TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP,
  "updated_at" TIMESTAMP(3) NOT NULL,
  CONSTRAINT "subscriptions_pkey" PRIMARY KEY ("id"),
  CONSTRAINT "subscriptions_company_id_fkey" FOREIGN KEY ("company_id") REFERENCES "companies"("id") ON DELETE CASCADE ON UPDATE CASCADE,
  CONSTRAINT "subscriptions_plan_id_fkey" FOREIGN KEY ("plan_id") REFERENCES "plans"("id") ON DELETE RESTRICT ON UPDATE CASCADE
);
CREATE INDEX IF NOT EXISTS "subscriptions_company_id_idx" ON "subscriptions"("company_id");

CREATE TABLE IF NOT EXISTS "entitlement_overrides" (
  "id" UUID NOT NULL,
  "company_id" UUID NOT NULL,
  "feature_key" TEXT NOT NULL,
  "limit_value" INTEGER,
  "enabled" BOOLEAN NOT NULL DEFAULT true,
  "reason" TEXT,
  "granted_by" UUID,
  "expires_at" TIMESTAMP(3),
  "created_at" TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT "entitlement_overrides_pkey" PRIMARY KEY ("id"),
  CONSTRAINT "entitlement_overrides_company_id_fkey" FOREIGN KEY ("company_id") REFERENCES "companies"("id") ON DELETE CASCADE ON UPDATE CASCADE
);
CREATE UNIQUE INDEX IF NOT EXISTS "entitlement_overrides_company_id_feature_key_key" ON "entitlement_overrides"("company_id", "feature_key");
CREATE INDEX IF NOT EXISTS "entitlement_overrides_company_id_idx" ON "entitlement_overrides"("company_id");

CREATE TABLE IF NOT EXISTS "usage_metrics" (
  "id" UUID NOT NULL,
  "company_id" UUID NOT NULL,
  "metric_key" TEXT NOT NULL,
  "period_ym" TEXT NOT NULL,
  "count" INTEGER NOT NULL DEFAULT 0,
  "updated_at" TIMESTAMP(3) NOT NULL,
  CONSTRAINT "usage_metrics_pkey" PRIMARY KEY ("id"),
  CONSTRAINT "usage_metrics_company_id_fkey" FOREIGN KEY ("company_id") REFERENCES "companies"("id") ON DELETE CASCADE ON UPDATE CASCADE
);
CREATE UNIQUE INDEX IF NOT EXISTS "usage_metrics_company_id_metric_key_period_ym_key" ON "usage_metrics"("company_id", "metric_key", "period_ym");
CREATE INDEX IF NOT EXISTS "usage_metrics_company_id_idx" ON "usage_metrics"("company_id");

CREATE TABLE IF NOT EXISTS "invoices" (
  "id" UUID NOT NULL,
  "company_id" UUID NOT NULL,
  "invoice_number" TEXT NOT NULL,
  "currency" TEXT NOT NULL DEFAULT 'INR',
  "subtotal_minor" INTEGER NOT NULL,
  "gst_rate_pct" INTEGER NOT NULL DEFAULT 18,
  "gst_minor" INTEGER NOT NULL,
  "total_minor" INTEGER NOT NULL,
  "gstin_customer" TEXT,
  "status" TEXT NOT NULL DEFAULT 'PAID',
  "provider" TEXT NOT NULL DEFAULT 'RAZORPAY',
  "external_pay_id" TEXT,
  "issued_at" TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT "invoices_pkey" PRIMARY KEY ("id"),
  CONSTRAINT "invoices_company_id_fkey" FOREIGN KEY ("company_id") REFERENCES "companies"("id") ON DELETE CASCADE ON UPDATE CASCADE
);
CREATE UNIQUE INDEX IF NOT EXISTS "invoices_invoice_number_key" ON "invoices"("invoice_number");
CREATE INDEX IF NOT EXISTS "invoices_company_id_idx" ON "invoices"("company_id");

CREATE TABLE IF NOT EXISTS "support_tickets" (
  "id" UUID NOT NULL,
  "company_id" UUID NOT NULL,
  "subject" TEXT NOT NULL,
  "description" TEXT NOT NULL,
  "priority" TEXT NOT NULL DEFAULT 'MEDIUM',
  "status" "TicketStatus" NOT NULL DEFAULT 'OPEN',
  "assigned_to" TEXT,
  "notes" TEXT,
  "created_at" TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP,
  "updated_at" TIMESTAMP(3) NOT NULL,
  CONSTRAINT "support_tickets_pkey" PRIMARY KEY ("id"),
  CONSTRAINT "support_tickets_company_id_fkey" FOREIGN KEY ("company_id") REFERENCES "companies"("id") ON DELETE CASCADE ON UPDATE CASCADE
);
CREATE INDEX IF NOT EXISTS "support_tickets_company_id_idx" ON "support_tickets"("company_id");

CREATE TABLE IF NOT EXISTS "feature_flags" (
  "id" UUID NOT NULL,
  "key" TEXT NOT NULL,
  "description" TEXT,
  "enabled" BOOLEAN NOT NULL DEFAULT false,
  "rules" JSONB,
  "updated_at" TIMESTAMP(3) NOT NULL,
  CONSTRAINT "feature_flags_pkey" PRIMARY KEY ("id")
);
CREATE UNIQUE INDEX IF NOT EXISTS "feature_flags_key_key" ON "feature_flags"("key");
