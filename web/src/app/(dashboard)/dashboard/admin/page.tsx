import { getServerSession } from "next-auth/next";
import { redirect } from "next/navigation";
import { authOptions } from "@/lib/auth";
import { isSuperAdmin } from "@/lib/rbac";
import { UserRole } from "@/types/next-auth";
import { AdminConsoleClient } from "@/components/enterprise/admin-console-client";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { ShieldAlert } from "lucide-react";

export const metadata = {
  title: "Trident Admin Console | DPDP Ready",
};

export default async function AdminPage() {
  const session = await getServerSession(authOptions);
  if (!session?.user?.companyId) {
    redirect("/login");
  }

  const role = (session.user.role || "MEMBER") as UserRole;
  if (!isSuperAdmin(role)) {
    return (
      <div className="max-w-2xl space-y-4">
        <h1 className="text-2xl font-bold">Trident Operations Console</h1>
        <Alert variant="destructive">
          <ShieldAlert className="h-4 w-4" />
          <AlertTitle>Forbidden</AlertTitle>
          <AlertDescription>
            This console is restricted to Trident Solutions SUPER_ADMIN operators.
          </AlertDescription>
        </Alert>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl sm:text-3xl font-extrabold tracking-tight">
          Trident Internal Operations Console
        </h1>
        <p className="text-sm text-muted-foreground mt-1">
          Multi-tenant lifecycle management, entitlement overrides, and platform feature flags.
        </p>
      </div>
      <AdminConsoleClient />
    </div>
  );
}
