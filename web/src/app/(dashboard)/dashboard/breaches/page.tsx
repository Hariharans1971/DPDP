import { BreachesClient } from "@/components/compliance/breaches-client";

export const metadata = {
  title: "Breach Incidents | DPDP Ready",
  description: "Log personal data breaches, containment steps, and DPBI notification records",
};

export default function BreachesPage() {
  return <BreachesClient />;
}
