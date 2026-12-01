import { describe, it, expect, beforeEach } from "vitest";
import { DataSourceService } from "@/lib/services/data-source-service";
import { StorageService } from "@/lib/services/storage-service";
import { MAX_FILE_SIZE, ALLOWED_EXTENSIONS } from "@/lib/validations/data-source";

describe("Data Sources & Scan Jobs Module", () => {
  const companyId = "c1000000-0000-0000-0000-000000000001";
  const otherCompanyId = "c2000000-0000-0000-0000-000000000002";

  it("validates file size constraints and allowed extensions correctly", () => {
    // 10MB limit check
    expect(MAX_FILE_SIZE).toBe(10 * 1024 * 1024);

    const validExtensions = [".csv", ".sql", ".json"];
    expect(ALLOWED_EXTENSIONS).toEqual(validExtensions);

    const isAllowed = (filename: string) => {
      const ext = "." + filename.split(".").pop()?.toLowerCase();
      return ALLOWED_EXTENSIONS.includes(ext);
    };

    expect(isAllowed("users.csv")).toBe(true);
    expect(isAllowed("schema.sql")).toBe(true);
    expect(isAllowed("fields.json")).toBe(true);
    expect(isAllowed("malicious.exe")).toBe(false);
    expect(isAllowed("document.pdf")).toBe(false);
  });

  it("creates a CSV data source, stores file locally, queues ScanJob with status QUEUED", async () => {
    const csvContent = "user_id,full_name,email,aadhaar\n1,Aaditya,a@test.com,123456789012\n";
    const buffer = Buffer.from(csvContent, "utf-8");

    const result = await DataSourceService.createDataSource({
      companyId,
      name: "Customer KYC Export",
      type: "CSV_FILE",
      description: "Batch export of verified customer KYC files",
      tags: ["kyc", "production", "pii"],
      file: {
        originalName: "kyc_sample.csv",
        buffer,
      },
    });

    // Verify Data Source
    expect(result.dataSource).toBeDefined();
    expect(result.dataSource.name).toBe("Customer KYC Export");
    expect(result.dataSource.type).toBe("CSV_FILE");
    expect(result.dataSource.status).toBe("PENDING");
    expect(result.dataSource.company_id).toBe(companyId);
    // Random UUID filename generated (never leaks original filename in storage URL)
    expect(result.dataSource.file_url).toMatch(
      new RegExp(`^/api/data-sources/storage/${companyId}/[0-9a-f-]+\\.csv$`)
    );
    expect(result.dataSource.file_url).not.toContain("kyc_sample.csv");

    // Verify ScanJob with status QUEUED (Requirement 4 & 5)
    expect(result.scanJob).toBeDefined();
    expect(result.scanJob.status).toBe("QUEUED");
    expect(result.scanJob.data_source_id).toBe(result.dataSource.id);
    expect(result.scanJob.company_id).toBe(companyId);

    // Verify local storage saved file
    const storedFile = await StorageService.getStoredFile(
      result.dataSource.file_url!.split("/api/data-sources/storage/")[1]
    );
    expect(storedFile).not.toBeNull();
    expect(storedFile?.toString("utf-8")).toContain("aadhaar");
  });

  it("creates a Manual Field Entry data source and stores structured schema", async () => {
    const manualFields = [
      { name: "phone_number", type: "PHONE", description: "Mobile contact" },
      { name: "pan_card", type: "PAN", description: "Income tax identifier" },
    ];

    const result = await DataSourceService.createDataSource({
      companyId,
      name: "Employee Portal Schema",
      type: "MANUAL_ENTRY",
      description: "Internal HR employee record schema",
      manualFields,
    });

    expect(result.dataSource.type).toBe("MANUAL_ENTRY");
    expect(result.scanJob.status).toBe("QUEUED");

    const stored = await StorageService.getStoredFile(
      result.dataSource.file_url!.split("/api/data-sources/storage/")[1]
    );
    expect(stored).not.toBeNull();
    const parsed = JSON.parse(stored!.toString("utf-8"));
    expect(parsed.fields.length).toBe(2);
    expect(parsed.fields[0].name).toBe("phone_number");
  });

  it("enforces tenant isolation between different companies", async () => {
    // Add data source for companyId
    const source1 = await DataSourceService.createDataSource({
      companyId,
      name: "Tenant 1 Exclusive Store",
      type: "WEBSITE_FORM",
      websiteUrl: "https://tenant1.com/signup",
    });

    // Query list for otherCompanyId
    const otherCompanyList = await DataSourceService.listDataSources(otherCompanyId);
    expect(otherCompanyList.some((s) => s.id === source1.dataSource.id)).toBe(false);

    // Fetch by id using otherCompanyId should return null
    const crossTenantGet = await DataSourceService.getDataSourceWithJobs(
      otherCompanyId,
      source1.dataSource.id
    );
    expect(crossTenantGet.dataSource).toBeNull();
  });

  it("triggers a new scan and updates scan status lifecycle", async () => {
    const source = await DataSourceService.createDataSource({
      companyId,
      name: "Financial Transactions",
      type: "DATABASE_SCHEMA",
      file: {
        originalName: "fin_schema.sql",
        buffer: Buffer.from("CREATE TABLE accounts (acc_no VARCHAR(20), balance NUMERIC);", "utf-8"),
      },
    });

    // Trigger on-demand scan
    const triggered = await DataSourceService.triggerScan(companyId, source.dataSource.id);
    expect(triggered.success).toBe(true);
    expect(triggered.scanJob?.status).toBe("QUEUED");

    // Fetch updated status
    const statusResult = await DataSourceService.getDataSourceWithJobs(companyId, source.dataSource.id);
    expect(statusResult.scanJobs.length).toBeGreaterThanOrEqual(2);
  });

  it("deletes data source and purges stored files from storage", async () => {
    const source = await DataSourceService.createDataSource({
      companyId,
      name: "Temporary Staged Export",
      type: "CSV_FILE",
      file: {
        originalName: "temp_purge.csv",
        buffer: Buffer.from("id,temp_token\n1,tok_xyz\n", "utf-8"),
      },
    });

    const fileRelativePath = source.dataSource.file_url!.split("/api/data-sources/storage/")[1];
    expect(await StorageService.getStoredFile(fileRelativePath)).not.toBeNull();

    // Delete data source
    const deleteResult = await DataSourceService.deleteDataSource(companyId, source.dataSource.id);
    expect(deleteResult.success).toBe(true);

    // Verify data source deleted from store
    const checkDeleted = await DataSourceService.getDataSourceWithJobs(companyId, source.dataSource.id);
    expect(checkDeleted.dataSource).toBeNull();

    // Verify file purged from storage
    const checkFile = await StorageService.getStoredFile(fileRelativePath);
    expect(checkFile).toBeNull();
  });
});
