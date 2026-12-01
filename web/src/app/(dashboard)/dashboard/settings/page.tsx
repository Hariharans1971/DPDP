import { getServerSession } from "next-auth/next";
import { authOptions } from "@/lib/auth";
import { CompanyService } from "@/lib/services/company-service";
import { SettingsForm } from "@/components/dashboard/settings-form";
import { MfaSecurityCard } from "@/components/dashboard/mfa-security-card";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { AlertCircle } from "lucide-react";

export const metadata = {
  title: "Workspace Settings | DPDP Ready",
  description: "Manage company settings, jurisdiction, and DPDP compliance parameters",
};

export default async function SettingsPage() {
  const session = await getServerSession(authOptions);
  const companyId = session?.user?.companyId;

  const company = companyId ? await CompanyService.getCompanyById(companyId) : null;

  if (!company) {
    return (
      <div className="space-y-6 max-w-4xl">
        <h1 className="text-2xl font-bold tracking-tight">Workspace Settings</h1>
        <Card className="border-destructive/30">
          <CardHeader>
            <div className="flex items-center gap-2 text-destructive">
              <AlertCircle className="h-5 w-5" />
              <CardTitle className="text-base">Workspace Not Found</CardTitle>
            </div>
          </CardHeader>
          <CardContent>
            <p className="text-sm text-muted-foreground">
              Could not retrieve company profile information for your session. Please try logging in again.
            </p>
          </CardContent>
        </Card>
      </div>
    );
  }

  return (
    <div className="space-y-6 max-w-4xl">
      <div>
        <h1 className="text-2xl sm:text-3xl font-extrabold tracking-tight">
          Workspace Settings
        </h1>
        <p className="text-sm text-muted-foreground mt-1">
          Configure organization profile, legal entity details, and statutory compliance parameters.
        </p>
      </div>

      <SettingsForm
        initialCompany={company}
        userRole={session?.user?.role || "MEMBER"}
      />

      <MfaSecurityCard />
    </div>
  );
}
