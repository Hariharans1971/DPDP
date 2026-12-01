import { NextRequest, NextResponse } from "next/server";
import { z } from "zod";
import { dbStore } from "@/lib/db-store";
import { ApiKeyService } from "@/lib/services/api-key-service";

const scimCreateSchema = z.object({
  userName: z.string().trim().email(),
  displayName: z.string().trim().min(2).max(120).optional(),
  externalId: z.string().trim().max(120).optional(),
  active: z.boolean().default(true),
});

async function authenticateScim(req: NextRequest) {
  const authz = req.headers.get("authorization") || "";
  const token = authz.startsWith("Bearer ") ? authz.slice(7).trim() : "";
  if (!token) return null;
  const verified = await ApiKeyService.verifyBearerKey(token, "scim:users");
  return verified.valid && verified.companyId ? verified.companyId : null;
}

export async function GET(req: NextRequest) {
  const companyId = await authenticateScim(req);
  if (!companyId) {
    return NextResponse.json(
      { schemas: ["urn:ietf:params:scim:api:messages:2.0:Error"], detail: "Unauthorized", status: "401" },
      { status: 401 }
    );
  }
  const users = await dbStore.findUsersByCompanyId(companyId);
  return NextResponse.json({
    schemas: ["urn:ietf:params:scim:api:messages:2.0:ListResponse"],
    totalResults: users.length,
    Resources: users.map((u) => ({
      id: u.id,
      userName: u.email,
      displayName: u.name,
      active: true,
    })),
  });
}

export async function POST(req: NextRequest) {
  const companyId = await authenticateScim(req);
  if (!companyId) {
    return NextResponse.json(
      { schemas: ["urn:ietf:params:scim:api:messages:2.0:Error"], detail: "Unauthorized", status: "401" },
      { status: 401 }
    );
  }

  let body: unknown;
  try {
    body = await req.json();
  } catch {
    return NextResponse.json({ detail: "Invalid JSON", status: "400" }, { status: 400 });
  }

  const parsed = scimCreateSchema.safeParse(body);
  if (!parsed.success) {
    return NextResponse.json({ detail: "Validation failed", status: "400" }, { status: 400 });
  }

  const existing = await dbStore.findUserByEmail(parsed.data.userName);
  if (existing) {
    return NextResponse.json({ detail: "User already exists", status: "409" }, { status: 409 });
  }

  const created = await dbStore.createUser({
    name: parsed.data.displayName || parsed.data.userName.split("@")[0],
    email: parsed.data.userName.toLowerCase(),
    password_hash: null,
    role: "MEMBER",
    company_id: companyId,
  });

  return NextResponse.json(
    {
      schemas: ["urn:ietf:params:scim:schemas:core:2.0:User"],
      id: created.id,
      userName: created.email,
      displayName: created.name,
      active: parsed.data.active,
    },
    { status: 201 }
  );
}
