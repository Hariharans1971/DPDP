import { ConsentClient } from "@/components/compliance/consent-client";

export const metadata = {
  title: "Consent Management | DPDP Ready",
  description: "Track Data Principal consents, versions, sources, and withdrawals",
};

export default function ConsentPage() {
  return <ConsentClient />;
}
