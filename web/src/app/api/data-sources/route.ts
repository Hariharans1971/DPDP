import { NextRequest, NextResponse } from "next/server";
import {
  requireAuthSession,
  safeServerErrorResponse,
} from "@/lib/api-route-helpers";
import { DataSourceType } from "@/lib/db-store";
import { DataSourceService } from "@/lib/services/data-source-service";
import { FileSecurityService } from "@/lib/services/file-security-service";
import {
  checkRateLimit,
  getClientIp,
  rateLimitExceededResponse,
} from "@/lib/services/rate-limit-service";
import { createDataSourceSchema, MAX_FILE_SIZE } from "@/lib/validations/data-source";

const MAX_UPLOAD_BODY_BYTES = MAX_FILE_SIZE + 2 * 1024 * 1024; // 12 MB multipart envelope

export async function GET() {
  const auth = await requireAuthSession();
  if ("response" in auth) return auth.response;

  const sources = await DataSourceService.listDataSources(auth.ctx.companyId);
  return NextResponse.json({
    success: true,
    data: sources,
  });
}

export async function POST(req: NextRequest) {
  const auth = await requireAuthSession();
  if ("response" in auth) return auth.response;

  const ip = getClientIp(req);
  const rate = await checkRateLimit(`upload:${auth.ctx.companyId}:${ip}`, 15, 60);
  if (!rate.allowed) {
    return rateLimitExceededResponse(
      rate,
      "Upload rate limit exceeded. Please wait before submitting more data sources."
    );
  }

  const contentLength = req.headers.get("content-length");
  if (contentLength) {
    const parsedLength = Number(contentLength);
    if (!Number.isFinite(parsedLength) || parsedLength > MAX_UPLOAD_BODY_BYTES) {
      return NextResponse.json(
        {
          success: false,
          error: {
            message: "Upload payload exceeds maximum allowed size (10 MB file limit).",
            type: "PAYLOAD_TOO_LARGE",
          },
        },
        { status: 413 }
      );
    }
  }

  const contentType = req.headers.get("content-type") || "";

  let name = "";
  let type: DataSourceType = "CSV_FILE";
  let description = "";
  let tagsString = "";
  let websiteUrl = "";
  let manualFieldsJson = "";
  let uploadedFileBuffer: Buffer | null = null;
  let originalFilename = "";

  try {
    if (contentType.includes("multipart/form-data")) {
      const formData = await req.formData();
      name = (formData.get("name") as string) || "";
      type = (formData.get("type") as DataSourceType) || "CSV_FILE";
      description = (formData.get("description") as string) || "";
      tagsString = (formData.get("tags") as string) || "";
      websiteUrl = (formData.get("websiteUrl") as string) || "";
      manualFieldsJson = (formData.get("manualFields") as string) || "";

      const file = formData.get("file") as File | null;
      if (file && file.name) {
        const bytes =
          typeof file.arrayBuffer === "function"
            ? await file.arrayBuffer()
            : await new Response(file).arrayBuffer();
        const candidateBuffer = Buffer.from(bytes);

        const fileCheck = await FileSecurityService.validateUploadedFile({
          filename: file.name,
          buffer: candidateBuffer,
          sourceType: type,
        });
        if (!fileCheck.valid) {
          return NextResponse.json(
            {
              success: false,
              error: {
                message: fileCheck.error || "Invalid uploaded file.",
                type: fileCheck.code || "INVALID_FILE",
              },
            },
            { status: 400 }
          );
        }

        uploadedFileBuffer = candidateBuffer;
        originalFilename = file.name;
      }
    } else {
      const rawText = await req.text();
      if (Buffer.byteLength(rawText, "utf8") > 1 * 1024 * 1024) {
        return NextResponse.json(
          {
            success: false,
            error: {
              message: "JSON request payload exceeds maximum allowed size.",
              type: "PAYLOAD_TOO_LARGE",
            },
          },
          { status: 413 }
        );
      }
      const json = JSON.parse(rawText);
      name = json.name || "";
      type = json.type || "CSV_FILE";
      description = json.description || "";
      tagsString = json.tags || "";
      websiteUrl = json.websiteUrl || "";
      if (json.manualFields) {
        manualFieldsJson = JSON.stringify(json.manualFields);
      }
    }
  } catch {
    return NextResponse.json(
      {
        success: false,
        error: { message: "Malformed upload or JSON payload.", type: "INVALID_PAYLOAD" },
      },
      { status: 400 }
    );
  }

  let manualFields: Array<{ name: string; type: string; description?: string }> | undefined =
    undefined;
  if (manualFieldsJson) {
    try {
      manualFields = JSON.parse(manualFieldsJson);
    } catch {
      return NextResponse.json(
        {
          success: false,
          error: { message: "Invalid JSON format for manual fields.", type: "VALIDATION_ERROR" },
        },
        { status: 400 }
      );
    }
  }

  const tags = tagsString
    ? tagsString
        .split(",")
        .map((t) => t.trim())
        .filter(Boolean)
    : undefined;

  const validated = createDataSourceSchema.safeParse({
    name,
    type,
    description,
    tags: tagsString,
    websiteUrl,
    manualFields,
  });

  if (!validated.success) {
    return NextResponse.json(
      {
        success: false,
        error: {
          message: "Validation failed",
          type: "VALIDATION_ERROR",
          details: validated.error.flatten().fieldErrors,
        },
      },
      { status: 400 }
    );
  }

  if ((type === "CSV_FILE" || type === "DATABASE_SCHEMA") && !uploadedFileBuffer) {
    return NextResponse.json(
      {
        success: false,
        error: {
          message: `Please upload a valid ${type === "CSV_FILE" ? ".csv" : ".sql"} file.`,
          type: "FILE_REQUIRED",
        },
      },
      { status: 400 }
    );
  }

  if (type === "MANUAL_ENTRY" && (!manualFields || manualFields.length === 0)) {
    return NextResponse.json(
      {
        success: false,
        error: {
          message: "Please define at least one field for manual schema entry.",
          type: "FIELDS_REQUIRED",
        },
      },
      { status: 400 }
    );
  }

  if (type === "WEBSITE_FORM" && !websiteUrl) {
    return NextResponse.json(
      {
        success: false,
        error: {
          message: "Please provide a valid website URL for form scanning.",
          type: "URL_REQUIRED",
        },
      },
      { status: 400 }
    );
  }

  try {
    const result = await DataSourceService.createDataSource({
      companyId: auth.ctx.companyId,
      name: validated.data.name,
      type: validated.data.type as DataSourceType,
      description: validated.data.description,
      tags,
      userId: auth.ctx.userId,
      file: uploadedFileBuffer
        ? {
            originalName: originalFilename,
            buffer: uploadedFileBuffer,
          }
        : undefined,
      manualFields,
      websiteUrl: validated.data.websiteUrl || undefined,
    });

    return NextResponse.json(
      {
        success: true,
        message: "Data source configured and initial scan job queued.",
        data: {
          dataSource: result.dataSource,
          scanJob: result.scanJob,
          celeryTaskId: result.celeryTaskId,
        },
      },
      { status: 201 }
    );
  } catch (error: unknown) {
    return safeServerErrorResponse(
      error,
      "Failed to create data source.",
      "CREATE_FAILED"
    );
  }
}
