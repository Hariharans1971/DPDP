"use client";

import * as React from "react";
import { useRouter } from "next/navigation";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import {
  FileSpreadsheet,
  Database,
  Globe,
  ListPlus,
  UploadCloud,
  Loader2,
  AlertCircle,
  Plus,
  Trash2,
  FileText,
  CheckCircle2,
} from "lucide-react";

import {
  createDataSourceSchema,
  CreateDataSourceInput,
  MAX_FILE_SIZE,
  ALLOWED_EXTENSIONS,
} from "@/lib/validations/data-source";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Card, CardContent, CardDescription, CardFooter, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";

export function NewDataSourceForm() {
  const router = useRouter();
  const [selectedType, setSelectedType] = React.useState<
    "CSV_FILE" | "DATABASE_SCHEMA" | "MANUAL_ENTRY" | "WEBSITE_FORM"
  >("CSV_FILE");
  const [selectedFile, setSelectedFile] = React.useState<File | null>(null);
  const [fileError, setFileError] = React.useState<string | null>(null);
  const [manualFields, setManualFields] = React.useState<
    Array<{ name: string; type: string; description: string }>
  >([
    { name: "full_name", type: "STRING", description: "Customer full name" },
    { name: "email_address", type: "EMAIL", description: "Primary communication email" },
    { name: "aadhaar_number", type: "AADHAAR", description: "12-digit Indian national UID" },
  ]);
  const [isLoading, setIsLoading] = React.useState<boolean>(false);
  const [formError, setFormError] = React.useState<string | null>(null);

  const {
    register,
    handleSubmit,
    setValue,
    formState: { errors },
  } = useForm<CreateDataSourceInput>({
    resolver: zodResolver(createDataSourceSchema),
    defaultValues: {
      name: "",
      type: "CSV_FILE",
      description: "",
      tags: "",
      websiteUrl: "",
    },
  });

  const handleTypeChange = (
    type: "CSV_FILE" | "DATABASE_SCHEMA" | "MANUAL_ENTRY" | "WEBSITE_FORM"
  ) => {
    setSelectedType(type);
    setValue("type", type);
    setFileError(null);
    setSelectedFile(null);
  };

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    setFileError(null);
    const file = e.target.files?.[0];
    if (!file) {
      setSelectedFile(null);
      return;
    }

    // 1. File size check (Non-empty and Max 10MB)
    if (file.size === 0) {
      setFileError("Uploaded file is empty (0 bytes). Please choose a non-empty file.");
      setSelectedFile(null);
      return;
    }

    if (file.size > MAX_FILE_SIZE) {
      setFileError(
        `File exceeds maximum 10 MB limit (${(file.size / (1024 * 1024)).toFixed(2)} MB).`
      );
      setSelectedFile(null);
      return;
    }

    // 2. Extension check
    const ext = "." + file.name.split(".").pop()?.toLowerCase();
    if (!ALLOWED_EXTENSIONS.includes(ext)) {
      setFileError(
        `Invalid file type '${ext}'. Please upload ${ALLOWED_EXTENSIONS.join(", ")} file.`
      );
      setSelectedFile(null);
      return;
    }

    setSelectedFile(file);
  };

  const addManualField = () => {
    setManualFields((prev) => [
      ...prev,
      { name: "", type: "STRING", description: "" },
    ]);
  };

  const removeManualField = (index: number) => {
    setManualFields((prev) => prev.filter((_, i) => i !== index));
  };

  const updateManualField = (
    index: number,
    field: "name" | "type" | "description",
    val: string
  ) => {
    setManualFields((prev) => {
      const copy = [...prev];
      copy[index] = { ...copy[index], [field]: val };
      return copy;
    });
  };

  const onSubmit = async (data: CreateDataSourceInput) => {
    setFormError(null);
    setIsLoading(true);

    try {
      // Validate file presence if file type
      if ((selectedType === "CSV_FILE" || selectedType === "DATABASE_SCHEMA") && !selectedFile) {
        setFileError(`Please select a valid ${selectedType === "CSV_FILE" ? ".csv" : ".sql"} file.`);
        setIsLoading(false);
        return;
      }

      if (selectedType === "MANUAL_ENTRY") {
        const invalidRow = manualFields.find((f) => !f.name.trim());
        if (invalidRow) {
          setFormError("All manual fields must have a valid Field Name.");
          setIsLoading(false);
          return;
        }
      }

      const formData = new FormData();
      formData.append("name", data.name);
      formData.append("type", selectedType);
      if (data.description) formData.append("description", data.description);
      if (data.tags) formData.append("tags", data.tags);
      if (data.websiteUrl) formData.append("websiteUrl", data.websiteUrl);

      if (selectedFile) {
        formData.append("file", selectedFile);
      }

      if (selectedType === "MANUAL_ENTRY") {
        formData.append("manualFields", JSON.stringify(manualFields));
      }

      const res = await fetch("/api/data-sources", {
        method: "POST",
        body: formData,
      });

      const json = await res.json();
      if (!res.ok || !json.success) {
        setFormError(json.error?.message || "Failed to create data source.");
      } else {
        router.push(`/dashboard/data-sources/${json.data.dataSource.id}`);
        router.refresh();
      }
    } catch {
      setFormError("Network error: Could not reach the data sources service.");
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <form onSubmit={handleSubmit(onSubmit)} className="space-y-6">
      {formError && (
        <Alert variant="destructive">
          <AlertCircle className="h-4 w-4" />
          <AlertDescription className="text-sm">{formError}</AlertDescription>
        </Alert>
      )}

      {/* 1. Basic Metadata */}
      <Card className="border shadow-xs">
        <CardHeader>
          <CardTitle className="text-base font-bold">1. Data Source Details</CardTitle>
          <CardDescription className="text-xs">
            Identify the data repository or schema to be scanned for personal identifiers.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="space-y-2">
            <Label htmlFor="sourceName">
              Data Source Name <span className="text-destructive">*</span>
            </Label>
            <Input
              id="sourceName"
              placeholder="e.g. Users Production DB, CRM Customer Export"
              disabled={isLoading}
              {...register("name")}
            />
            {errors.name && (
              <p className="text-xs text-destructive">{errors.name.message}</p>
            )}
          </div>

          <div className="space-y-2">
            <Label>Data Source Type</Label>
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
              {/* Option 1: CSV */}
              <div
                onClick={() => handleTypeChange("CSV_FILE")}
                className={`cursor-pointer border rounded-xl p-3.5 flex flex-col items-start gap-2 transition-all ${
                  selectedType === "CSV_FILE"
                    ? "border-emerald-600 bg-emerald-50/50 dark:bg-emerald-950/20 ring-1 ring-emerald-600"
                    : "hover:bg-muted/50 border-input"
                }`}
              >
                <div className="flex items-center gap-2 text-sm font-semibold">
                  <FileSpreadsheet className="h-4 w-4 text-emerald-600" />
                  <span>CSV File</span>
                </div>
                <p className="text-[11px] text-muted-foreground leading-tight">
                  Upload CSV data exports containing sample personal data records.
                </p>
              </div>

              {/* Option 2: SQL */}
              <div
                onClick={() => handleTypeChange("DATABASE_SCHEMA")}
                className={`cursor-pointer border rounded-xl p-3.5 flex flex-col items-start gap-2 transition-all ${
                  selectedType === "DATABASE_SCHEMA"
                    ? "border-emerald-600 bg-emerald-50/50 dark:bg-emerald-950/20 ring-1 ring-emerald-600"
                    : "hover:bg-muted/50 border-input"
                }`}
              >
                <div className="flex items-center gap-2 text-sm font-semibold">
                  <Database className="h-4 w-4 text-emerald-600" />
                  <span>SQL Schema</span>
                </div>
                <p className="text-[11px] text-muted-foreground leading-tight">
                  DDL/SQL dump file to discover database tables and column definitions.
                </p>
              </div>

              {/* Option 3: Manual */}
              <div
                onClick={() => handleTypeChange("MANUAL_ENTRY")}
                className={`cursor-pointer border rounded-xl p-3.5 flex flex-col items-start gap-2 transition-all ${
                  selectedType === "MANUAL_ENTRY"
                    ? "border-emerald-600 bg-emerald-50/50 dark:bg-emerald-950/20 ring-1 ring-emerald-600"
                    : "hover:bg-muted/50 border-input"
                }`}
              >
                <div className="flex items-center gap-2 text-sm font-semibold">
                  <ListPlus className="h-4 w-4 text-emerald-600" />
                  <span>Manual Entry</span>
                </div>
                <p className="text-[11px] text-muted-foreground leading-tight">
                  Manually define schema field names and types for internal apps.
                </p>
              </div>

              {/* Option 4: Website URL */}
              <div
                onClick={() => handleTypeChange("WEBSITE_FORM")}
                className={`cursor-pointer border rounded-xl p-3.5 flex flex-col items-start gap-2 transition-all ${
                  selectedType === "WEBSITE_FORM"
                    ? "border-emerald-600 bg-emerald-50/50 dark:bg-emerald-950/20 ring-1 ring-emerald-600"
                    : "hover:bg-muted/50 border-input"
                }`}
              >
                <div className="flex items-center gap-2 text-sm font-semibold">
                  <Globe className="h-4 w-4 text-emerald-600" />
                  <span>Website URL</span>
                </div>
                <p className="text-[11px] text-muted-foreground leading-tight">
                  Target public web forms and signup workflows for future crawling.
                </p>
              </div>
            </div>
          </div>
        </CardContent>
      </Card>

      {/* 2. Source Configuration (File Upload / Manual / URL) */}
      <Card className="border shadow-xs">
        <CardHeader>
          <CardTitle className="text-base font-bold">2. Upload & Configuration</CardTitle>
          <CardDescription className="text-xs">
            {selectedType === "CSV_FILE" && "Upload a structured .csv file (Max 10 MB)."}
            {selectedType === "DATABASE_SCHEMA" && "Upload a .sql schema file (Max 10 MB)."}
            {selectedType === "MANUAL_ENTRY" && "Specify the field names and anticipated types."}
            {selectedType === "WEBSITE_FORM" && "Enter the website domain or form URL."}
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          {/* File Upload Zone */}
          {(selectedType === "CSV_FILE" || selectedType === "DATABASE_SCHEMA") && (
            <div className="space-y-3">
              <div className="border-2 border-dashed rounded-xl p-6 text-center hover:bg-muted/20 transition-colors flex flex-col items-center justify-center gap-2">
                <UploadCloud className="h-8 w-8 text-emerald-600" />
                <div className="text-xs text-muted-foreground">
                  <span className="font-semibold text-foreground">Click to browse</span> or drag and drop your file here
                </div>
                <p className="text-[11px] text-muted-foreground">
                  Supported formats:{" "}
                  <span className="font-mono text-emerald-700 dark:text-emerald-300">
                    {selectedType === "CSV_FILE" ? ".csv" : ".sql, .json"}
                  </span>{" "}
                  (Maximum 10 MB)
                </p>
                <Input
                  type="file"
                  accept={selectedType === "CSV_FILE" ? ".csv" : ".sql,.json"}
                  onChange={handleFileChange}
                  disabled={isLoading}
                  className="max-w-xs mt-2 text-xs"
                />
              </div>

              {selectedFile && (
                <div className="flex items-center justify-between p-3 border rounded-lg bg-emerald-50/40 dark:bg-emerald-950/20 text-xs">
                  <div className="flex items-center gap-2">
                    <CheckCircle2 className="h-4 w-4 text-emerald-600" />
                    <span className="font-medium text-foreground">{selectedFile.name}</span>
                    <Badge variant="outline" className="text-[10px]">
                      {(selectedFile.size / 1024).toFixed(1)} KB
                    </Badge>
                  </div>
                  <Button
                    type="button"
                    variant="ghost"
                    size="sm"
                    onClick={() => setSelectedFile(null)}
                    className="h-7 text-xs text-muted-foreground hover:text-destructive"
                  >
                    Remove
                  </Button>
                </div>
              )}

              {fileError && (
                <Alert variant="destructive">
                  <AlertCircle className="h-4 w-4" />
                  <AlertDescription className="text-xs">{fileError}</AlertDescription>
                </Alert>
              )}
            </div>
          )}

          {/* Manual Entry Editor */}
          {selectedType === "MANUAL_ENTRY" && (
            <div className="space-y-3">
              <div className="space-y-2">
                {manualFields.map((field, idx) => (
                  <div
                    key={idx}
                    className="flex flex-col sm:flex-row items-start sm:items-center gap-2 p-2.5 rounded-lg border bg-card"
                  >
                    <div className="flex-1 w-full sm:w-auto">
                      <Input
                        placeholder="Field Name (e.g. phone_number)"
                        value={field.name}
                        onChange={(e) => updateManualField(idx, "name", e.target.value)}
                        className="h-8 text-xs font-mono"
                      />
                    </div>
                    <div className="w-full sm:w-40">
                      <select
                        value={field.type}
                        onChange={(e) => updateManualField(idx, "type", e.target.value)}
                        className="h-8 w-full rounded-md border border-input bg-background px-2 text-xs"
                      >
                        <option value="STRING">Text / String</option>
                        <option value="EMAIL">Email Address</option>
                        <option value="PHONE">Phone Number</option>
                        <option value="AADHAAR">Aadhaar (UIDAI)</option>
                        <option value="PAN">PAN Card</option>
                        <option value="FINANCIAL">Bank / Financial</option>
                        <option value="NUMBER">Numeric ID</option>
                        <option value="DATE">Date / Timestamp</option>
                      </select>
                    </div>
                    <div className="flex-1 w-full sm:w-auto">
                      <Input
                        placeholder="Purpose / Description"
                        value={field.description}
                        onChange={(e) => updateManualField(idx, "description", e.target.value)}
                        className="h-8 text-xs"
                      />
                    </div>
                    {manualFields.length > 1 && (
                      <Button
                        type="button"
                        variant="ghost"
                        size="icon"
                        onClick={() => removeManualField(idx)}
                        className="h-8 w-8 text-muted-foreground hover:text-destructive shrink-0"
                      >
                        <Trash2 className="h-4 w-4" />
                      </Button>
                    )}
                  </div>
                ))}
              </div>

              <Button
                type="button"
                variant="outline"
                size="sm"
                onClick={addManualField}
                className="gap-1.5 text-xs"
              >
                <Plus className="h-3.5 w-3.5" />
                Add Another Field
              </Button>
            </div>
          )}

          {/* Website URL Entry */}
          {selectedType === "WEBSITE_FORM" && (
            <div className="space-y-2">
              <Label htmlFor="websiteUrl">Target Website URL</Label>
              <Input
                id="websiteUrl"
                type="url"
                placeholder="https://company.in/signup"
                disabled={isLoading}
                {...register("websiteUrl")}
              />
              {errors.websiteUrl && (
                <p className="text-xs text-destructive">{errors.websiteUrl.message}</p>
              )}
            </div>
          )}
        </CardContent>
      </Card>

      {/* 3. Description & Metadata */}
      <Card className="border shadow-xs">
        <CardHeader>
          <CardTitle className="text-base font-bold">3. Compliance Annotations</CardTitle>
          <CardDescription className="text-xs">
            Optional metadata for statutory Record of Processing Activities (ROPA).
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="space-y-2">
            <Label htmlFor="description">Description</Label>
            <textarea
              id="description"
              rows={3}
              placeholder="Primary user profile store processed under customer consent..."
              className="flex w-full rounded-md border border-input bg-background px-3 py-2 text-xs ring-offset-background placeholder:text-muted-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
              disabled={isLoading}
              {...register("description")}
            />
            {errors.description && (
              <p className="text-xs text-destructive">{errors.description.message}</p>
            )}
          </div>

          <div className="space-y-2">
            <Label htmlFor="tags">Tags (Comma Separated)</Label>
            <Input
              id="tags"
              placeholder="production, user-facing, payments, pii"
              disabled={isLoading}
              {...register("tags")}
            />
          </div>
        </CardContent>
        <CardFooter className="flex justify-end gap-3 border-t pt-4">
          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={() => router.push("/dashboard/data-sources")}
            disabled={isLoading}
          >
            Cancel
          </Button>
          <Button
            type="submit"
            size="sm"
            className="bg-emerald-600 hover:bg-emerald-700 text-white gap-2"
            disabled={isLoading}
          >
            {isLoading && <Loader2 className="h-4 w-4 animate-spin" />}
            Save & Queue Scan
          </Button>
        </CardFooter>
      </Card>
    </form>
  );
}
