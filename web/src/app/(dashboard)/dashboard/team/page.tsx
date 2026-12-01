import { getServerSession } from "next-auth/next";
import { authOptions } from "@/lib/auth";
import { UserService } from "@/lib/services/user-service";
import { CompanyService } from "@/lib/services/company-service";
import { TeamManager } from "@/components/dashboard/team-manager";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { AlertCircle } from "lucide-react";

export const metadata = {
  title: "Team Management | DPDP Ready",
  description: "Manage team members, roles, and access control for DPDP compliance workspace",
};

export default async function TeamPage() {
  const session = await getServerSession(authOptions);
  const companyId = session?.user?.companyId;

  if (!companyId) {
    return (
      <div className="space-y-6 max-w-4xl">
        <h1 className="text-2xl font-bold tracking-tight">Team Management</h1>
        <Card className="border-destructive/30">
          <CardHeader>
            <div className="flex items-center gap-2 text-destructive">
              <AlertCircle className="h-5 w-5" />
              <CardTitle className="text-base">Workspace Session Missing</CardTitle>
            </div>
          </CardHeader>
          <CardContent>
            <p className="text-sm text-muted-foreground">
              Could not determine your company workspace. Please log in again.
            </p>
          </CardContent>
        </Card>
      </div>
    );
  }

  const [members, company] = await Promise.all([
    UserService.getCompanyTeam(companyId),
    CompanyService.getCompanyById(companyId),
  ]);

  return (
    <div className="space-y-6 max-w-5xl">
      <TeamManager
        initialMembers={members}
        currentUserId={session.user.id}
        currentUserRole={session.user.role || "MEMBER"}
        companyName={company?.name || session.user.companyName || "Organization Workspace"}
      />
    </div>
  );
}
