import { NextRequest, NextResponse } from "next/server";
import { z } from "zod";
import {
  parseValidatedBody,
  requireAuthSession,
  requirePermission,
  safeServerErrorResponse,
} from "@/lib/api-route-helpers";
import { GovernanceIntelService } from "@/lib/services/governance-intel-service";

const governanceActionSchema = z.discriminatedUnion("action", [
  z.object({
    action: z.literal("add_evidence"),
    control_code: z.string().trim().min(2).max(60),
    title: z.string().trim().min(3).max(200),
    verification_method: z.string().trim().min(2).max(120),
    source: z.string().trim().min(2).max(120),
    limitations: z.string().trim().max(300).optional(),
  }),
  z.object({
    action: z.literal("register_ai_tool"),
    name: z.string().trim().min(2).max(120),
    vendor: z.string().trim().min(2).max(120),
    approval_status: z.enum(["APPROVED", "SHADOW_UNAPPROVED", "BLOCKED"]),
    pii_redaction_enforced: z.boolean(),
  }),
]);

export async function GET() {
  const auth = await requireAuthSession();
  if ("response" in auth) return auth.response;

  const permErr = requirePermission(auth.ctx, "risks:read");
  if (permErr) return permErr;

  try {
    const [evidence, detectiveFindings] = await Promise.all([
      GovernanceIntelService.listEvidenceChain(auth.ctx.companyId),
      GovernanceIntelService.runPrivacyRiskDetective(auth.ctx.companyId),
    ]);
    return NextResponse.json({
      success: true,
      data: {
        regulatory_catalogue: GovernanceIntelService.getRegulatoryCatalogue(),
        evidence_chain: evidence,
        chain_integrity: GovernanceIntelService.verifyEvidenceChainIntegrity(evidence),
        ai_tools: GovernanceIntelService.listAiTools(auth.ctx.companyId),
        detective_findings: detectiveFindings,
      },
    });
  } catch (err: unknown) {
    return safeServerErrorResponse(err, "Failed to load governance intelligence.", "GOVERNANCE_ERROR");
  }
}

export async function POST(req: NextRequest) {
  const auth = await requireAuthSession();
  if ("response" in auth) return auth.response;

  const permErr = requirePermission(auth.ctx, "risks:write");
  if (permErr) return permErr;

  const parsed = await parseValidatedBody(req, governanceActionSchema);
  if ("response" in parsed) return parsed.response;

  try {
    if (parsed.data.action === "add_evidence") {
      const entry = await GovernanceIntelService.addEvidenceRecord(auth.ctx.companyId, {
        ...parsed.data,
        verified_by: auth.ctx.userId,
      });
      return NextResponse.json({ success: true, data: entry }, { status: 201 });
    }

    const tool = GovernanceIntelService.registerAiTool(auth.ctx.companyId, parsed.data);
    return NextResponse.json({ success: true, data: tool }, { status: 201 });
  } catch (err: unknown) {
    return safeServerErrorResponse(err, "Failed to save governance action.", "GOVERNANCE_WRITE_ERROR");
  }
}
