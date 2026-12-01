"use client";

import { AlertCircle, RefreshCw } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";

export default function DataSourcesError({
  error,
  reset,
}: {
  error: Error & { digest?: string };
  reset: () => void;
}) {
  return (
    <div className="space-y-4 max-w-4xl mx-auto">
      <Alert variant="destructive">
        <AlertCircle className="h-4 w-4" />
        <AlertTitle>Unable to load Data Sources</AlertTitle>
        <AlertDescription className="text-xs mt-1">
          {error.message || "An unexpected error occurred while loading your workspace data sources."}
        </AlertDescription>
      </Alert>
      <Button variant="outline" size="sm" onClick={reset} className="gap-2 text-xs">
        <RefreshCw className="h-3.5 w-3.5" />
        Try Again
      </Button>
    </div>
  );
}
