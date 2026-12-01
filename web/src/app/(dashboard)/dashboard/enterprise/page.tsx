import { getServerSession } from "next-auth/next";
import { redirect } from "next/navigation";
import { authOptions } from "@/lib/auth";
import { EnterpriseGrcClient } from "@/components/enterprise/enterprise-grc-client";

export const metadata = {
  title: "Enterprise GRC & Connectors | DPDP Ready",
};

export default async function EnterprisePage() {
  const session = await getServerSession(authOptions);
  if (!session?.user?.companyId) {
    redirect("/login");
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl sm:text-3xl font-extrabold tracking-tight">
          Enterprise GRC, Consent SDK & Connectors
        </h1>
        <p className="text-sm text-muted-foreground mt-1">
          Manage third-party processors, privacy risks, SaaS connectors, and bilingual consent widgets.
        </p>
      </div>
      <EnterpriseGrcClient companyId={session.user.companyId} />
    </div>
  );
}
