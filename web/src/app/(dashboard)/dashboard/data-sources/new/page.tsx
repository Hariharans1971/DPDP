import Link from "next/link";
import { ArrowLeft } from "lucide-react";
import { Button } from "@/components/ui/button";
import { NewDataSourceForm } from "@/components/data-sources/new-data-source-form";

export const metadata = {
  title: "Add Data Source | DPDP Ready",
  description: "Configure CSV, SQL schema, manual field entries, or website URLs for discovery scanning",
};

export default function NewDataSourcePage() {
  return (
    <div className="space-y-6 max-w-4xl mx-auto">
      <div className="flex items-center gap-3">
        <Button asChild variant="ghost" size="icon" className="h-8 w-8">
          <Link href="/dashboard/data-sources">
            <ArrowLeft className="h-4 w-4" />
          </Link>
        </Button>
        <div>
          <h1 className="text-2xl sm:text-3xl font-extrabold tracking-tight">
            Add Data Source
          </h1>
          <p className="text-xs sm:text-sm text-muted-foreground mt-0.5">
            Register datasets and schemas to initiate automated personal data classification.
          </p>
        </div>
      </div>

      <NewDataSourceForm />
    </div>
  );
}
