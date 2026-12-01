-- AlterTable
ALTER TABLE "companies" ADD COLUMN IF NOT EXISTS "ai_enabled" BOOLEAN NOT NULL DEFAULT true;
