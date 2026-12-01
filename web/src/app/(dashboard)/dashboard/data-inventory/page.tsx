import { Layers, FileSpreadsheet } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";

export const metadata = {
  title: "Data Inventory | DPDP Ready",
  description: "Record of Processing Activities (ROPA) under Section 5 & 6 of DPDP Act",
};

export default function DataInventoryPage() {
  return (
    <div className="space-y-6 max-w-5xl">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl sm:text-3xl font-extrabold tracking-tight">Data Inventory (ROPA)</h1>
          <p className="text-sm text-muted-foreground mt-1">
            Maintain itemized digital personal data catalog, storage locations, and legal bases.
          </p>
        </div>
        <Button variant="outline" className="gap-2 text-xs">
          <FileSpreadsheet className="h-4 w-4" />
          Export ROPA Matrix
        </Button>
      </div>

      <Card className="border-dashed">
        <CardHeader className="text-center py-12">
          <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-full bg-emerald-50 dark:bg-emerald-950 text-emerald-600">
            <Layers className="h-6 w-6" />
          </div>
          <CardTitle className="text-lg mt-4">Personal Data Inventory is Empty</CardTitle>
          <CardDescription className="max-w-md mx-auto text-xs mt-1">
            Connect data sources or trigger automated scanning to classify personal data identifiers (Aadhaar, PAN, contact data, financial details).
          </CardDescription>
        </CardHeader>
      </Card>
    </div>
  );
}
