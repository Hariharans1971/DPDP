import { getServerSession } from "next-auth/next";
import { redirect } from "next/navigation";
import { authOptions } from "@/lib/auth";
import { BillingClient } from "@/components/enterprise/billing-client";

export const metadata = {
  title: "Billing & Plan Entitlements | DPDP Ready",
};

export default async function BillingPage() {
  const session = await getServerSession(authOptions);
  if (!session?.user?.companyId) {
    redirect("/login");
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl sm:text-3xl font-extrabold tracking-tight">
          Subscription, Usage & GST Billing
        </h1>
        <p className="text-sm text-muted-foreground mt-1">
          Manage your DPDP Ready plan tier, Razorpay/Stripe billing, and tax-ready invoices.
        </p>
      </div>
      <BillingClient />
    </div>
  );
}
