-- Widen encrypted data subject name columns to TEXT for AES-256-GCM ciphertext (idempotent)
DO $$
BEGIN
  IF to_regclass('public.consent_records') IS NOT NULL THEN
    ALTER TABLE "consent_records" ALTER COLUMN "data_subject_name" TYPE TEXT;
  END IF;
  IF to_regclass('public.data_subject_requests') IS NOT NULL THEN
    ALTER TABLE "data_subject_requests" ALTER COLUMN "requester_name" TYPE TEXT;
  END IF;
END $$;
