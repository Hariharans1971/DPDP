import { Loader2 } from "lucide-react";
import { Card, CardContent } from "@/components/ui/card";

export default function DataSourceDetailLoading() {
  return (
    <div className="space-y-6 max-w-5xl mx-auto">
      <div className="flex items-center justify-between">
        <div className="space-y-2">
          <div className="h-7 w-64 rounded-md bg-muted animate-pulse" />
          <div className="h-4 w-80 rounded-md bg-muted animate-pulse" />
        </div>
        <div className="flex gap-2">
          <div className="h-8 w-24 rounded-md bg-muted animate-pulse" />
          <div className="h-8 w-28 rounded-md bg-muted animate-pulse" />
        </div>
      </div>

      <Card className="border shadow-xs">
        <CardContent className="py-16 flex flex-col items-center justify-center gap-3 text-muted-foreground">
          <Loader2 className="h-7 w-7 animate-spin text-emerald-600" />
          <span className="text-xs font-medium">Loading data source & scan job status...</span>
        </CardContent>
      </Card>
    </div>
  );
}
