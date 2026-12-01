import { describe, it, expect } from "vitest";
import { z } from "zod";

// Zod schemas mirroring database models for strict validation
const userRoleSchema = z.enum(["OWNER", "ADMIN", "MEMBER"]);
const taskStatusSchema = z.enum(["TODO", "IN_PROGRESS", "DONE", "BLOCKED"]);
const taskPrioritySchema = z.enum(["LOW", "MEDIUM", "HIGH", "CRITICAL"]);
const documentLanguageSchema = z.enum(["EN", "TA"]);
const documentTypeSchema = z.enum([
  "PRIVACY_NOTICE",
  "CONSENT_TEXT",
  "RETENTION_POLICY",
  "BREACH_RESPONSE_CHECKLIST",
  "DATA_PROCESSING_REGISTER",
  "DATA_SUBJECT_REQUEST_WORKFLOW",
]);

const companyInputSchema = z.object({
  id: z.string().uuid(),
  name: z.string().min(2),
  country: z.string().default("IN"),
  dpdp_readiness_score: z.number().min(0).max(100).default(0),
});

const userInputSchema = z.object({
  id: z.string().uuid(),
  name: z.string().min(2),
  email: z.string().email(),
  password_hash: z.string().min(10).nullable().optional(),
  role: userRoleSchema,
  company_id: z.string().uuid(),
});

describe("Database Model & Schema Validations", () => {
  it("validates demo company entity schema correctly", () => {
    const validCompany = {
      id: "a0000000-0000-0000-0000-000000000001",
      name: "Acme FinTech Technologies Private Limited",
      country: "IN",
      dpdp_readiness_score: 78.5,
    };
    const parsed = companyInputSchema.parse(validCompany);
    expect(parsed.id).toBe(validCompany.id);
    expect(parsed.name).toBe(validCompany.name);
    expect(parsed.dpdp_readiness_score).toBe(78.5);
  });

  it("validates demo user and rejects invalid roles", () => {
    const validUser = {
      id: "b0000000-0000-0000-0000-000000000001",
      name: "Priya Sharma",
      email: "admin@acmefintech.in",
      password_hash: "$2b$12$K8d.O1b8sN4e6v7P1q0.7e4U7i1o2P3q4R5s6T7u8V9w0X1y2Z3a4",
      role: "OWNER" as const,
      company_id: "a0000000-0000-0000-0000-000000000001",
    };
    expect(() => userInputSchema.parse(validUser)).not.toThrow();

    const invalidUser = {
      ...validUser,
      role: "SUPERUSER",
    };
    expect(() => userInputSchema.parse(invalidUser)).toThrow();
  });

  it("validates compliance task and document enum types", () => {
    expect(taskStatusSchema.parse("IN_PROGRESS")).toBe("IN_PROGRESS");
    expect(taskPrioritySchema.parse("CRITICAL")).toBe("CRITICAL");
    expect(documentLanguageSchema.parse("TA")).toBe("TA");
    expect(documentLanguageSchema.parse("EN")).toBe("EN");
    expect(documentTypeSchema.parse("PRIVACY_NOTICE")).toBe("PRIVACY_NOTICE");
  });
});
