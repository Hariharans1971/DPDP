import {
  PrismaClient,
  UserRole,
  TaskStatus,
  TaskPriority,
  DocumentType,
  DocumentLanguage,
  DocumentStatus,
  DataSourceType,
  DataSourceStatus,
  ScanJobStatus,
} from "@prisma/client";
import bcrypt from "bcryptjs";
import crypto from "crypto";

const prisma = new PrismaClient();

export const DEMO_COMPANY_ID = "a0000000-0000-0000-0000-000000000001";
export const DEMO_ADMIN_USER_ID = "b0000000-0000-0000-0000-000000000001";
export const DEMO_SOURCE_ID = "e0000000-0000-0000-0000-000000000001";
export const DEMO_SCAN_JOB_ID = "f0000000-0000-0000-0000-000000000001";

async function main() {
  console.log("Seeding database with demo company, owner user, sample CSV source, and fields...");

  // 1. Upsert Demo Company
  const company = await prisma.company.upsert({
    where: { id: DEMO_COMPANY_ID },
    update: {},
    create: {
      id: DEMO_COMPANY_ID,
      name: "Acme FinTech Technologies Private Limited",
      industry: "Banking & Financial Services (BFSI)",
      website: "https://acmefintech.in",
      country: "IN",
      state: "Karnataka",
      dpdp_readiness_score: 78.5,
    },
  });
  console.log(`Created/Verified Demo Company: ${company.name} (${company.id})`);

  // 2. Upsert Demo Owner User (valid bcryptjs hash for "Password@123")
  const passwordHash = await bcrypt.hash("Password@123", 12);

  const adminUser = await prisma.user.upsert({
    where: { email: "admin@acmefintech.in" },
    update: { password_hash: passwordHash },
    create: {
      id: DEMO_ADMIN_USER_ID,
      name: "Priya Sharma",
      email: "admin@acmefintech.in",
      password_hash: passwordHash,
      role: UserRole.OWNER,
      company_id: company.id,
    },
  });
  console.log(`Created/Verified Demo Admin User: ${adminUser.name} (${adminUser.email})`);

  // 3. Create Sample Statutory Notice Document (Section 5 DPDP Act)
  await prisma.document.upsert({
    where: { id: "c0000000-0000-0000-0000-000000000001" },
    update: {},
    create: {
      id: "c0000000-0000-0000-0000-000000000001",
      company_id: company.id,
      type: DocumentType.PRIVACY_NOTICE,
      language: DocumentLanguage.EN,
      title: "Statutory Personal Data Processing Notice",
      content: "This notice is provided in compliance with Section 5 of the Digital Personal Data Protection Act, 2023. Acme FinTech processes personal data solely for KYC verification, loan underwriting, and regulatory compliance. You have the right to withdraw consent and exercise Data Principal rights at any time.",
      status: DocumentStatus.APPROVED,
      created_by: adminUser.id,
    },
  });

  // 4. Create Initial Compliance Task
  await prisma.complianceTask.upsert({
    where: { id: "d0000000-0000-0000-0000-000000000001" },
    update: {},
    create: {
      id: "d0000000-0000-0000-0000-000000000001",
      company_id: company.id,
      title: "Publish Multilingual Consent Notices in Scheduled Languages",
      description: "Ensure customer-facing website forms provide bilingual options in English and Tamil per Section 5(3) guidelines.",
      status: TaskStatus.IN_PROGRESS,
      priority: TaskPriority.HIGH,
      owner_id: adminUser.id,
      due_date: new Date(Date.now() + 14 * 24 * 60 * 60 * 1000),
    },
  });

  // 5. Create Sample CSV DataSource, ScanJob, and Hashed Personal DataFields (no raw PII)
  await prisma.dataSource.upsert({
    where: { id: DEMO_SOURCE_ID },
    update: {},
    create: {
      id: DEMO_SOURCE_ID,
      company_id: company.id,
      name: "Demo Customer KYC CSV",
      type: DataSourceType.CSV_FILE,
      status: DataSourceStatus.COMPLETED,
      created_by: adminUser.id,
    },
  });

  await prisma.scanJob.upsert({
    where: { id: DEMO_SCAN_JOB_ID },
    update: {},
    create: {
      id: DEMO_SCAN_JOB_ID,
      company_id: company.id,
      data_source_id: DEMO_SOURCE_ID,
      status: ScanJobStatus.COMPLETED,
      started_at: new Date(),
      completed_at: new Date(),
      result_summary: { detected_fields: 3, pii_fields: 3 },
    },
  });

  const sampleFields = [
    {
      id: "f1000000-0000-0000-0000-000000000001",
      field_name: "email",
      detected_data_type: "EMAIL",
      sensitivity: "HIGH",
      sample_value_hash: crypto.createHash("sha256").update("demo-email").digest("hex"),
      location: "column:email",
      purpose: "Account notifications and authentication",
    },
    {
      id: "f1000000-0000-0000-0000-000000000002",
      field_name: "phone",
      detected_data_type: "PHONE_NUMBER",
      sensitivity: "HIGH",
      sample_value_hash: crypto.createHash("sha256").update("demo-phone").digest("hex"),
      location: "column:phone",
      purpose: "OTP verification and grievance contact",
    },
    {
      id: "f1000000-0000-0000-0000-000000000003",
      field_name: "pan_number",
      detected_data_type: "PAN",
      sensitivity: "CRITICAL",
      sample_value_hash: crypto.createHash("sha256").update("demo-pan").digest("hex"),
      location: "column:pan_number",
      purpose: "Statutory KYC compliance",
    },
  ];

  for (const field of sampleFields) {
    await prisma.$executeRaw`
      INSERT INTO data_fields (
        id, data_source_id, field_name, detected_data_type, sensitivity,
        sample_value_hash, location, purpose, is_encrypted, is_required,
        confidence_score, needs_review, created_at, updated_at
      )
      VALUES (
        ${field.id}::uuid, ${DEMO_SOURCE_ID}::uuid, ${field.field_name},
        ${field.detected_data_type}, ${field.sensitivity}::data_sensitivity,
        ${field.sample_value_hash}, ${field.location}, ${field.purpose},
        false, true, 0.99, false, NOW(), NOW()
      )
      ON CONFLICT (id) DO NOTHING
    `;
  }

  console.log("Seed data successfully completed.");
}

main()
  .catch((e) => {
    console.error("Error seeding database:", e);
    process.exit(1);
  })
  .finally(async () => {
    await prisma.$disconnect();
  });
