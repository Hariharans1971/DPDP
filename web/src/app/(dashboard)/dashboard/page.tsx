import { getServerSession } from "next-auth/next";

import { ReadinessOverviewClient } from "@/components/dashboard/readiness-overview-client";
import { authOptions } from "@/lib/auth";
import { CompanyService } from "@/lib/services/company-service";

export default async function DashboardPage() {
  const session = await getServerSession(authOptions);
  const companyId = session?.user?.companyId;
  const company = companyId ? await CompanyService.getCompanyById(companyId) : null;
  const companyName =
    company?.name || session?.user?.companyName || "Your Organization";

  return <ReadinessOverviewClient companyName={companyName} />;
}
