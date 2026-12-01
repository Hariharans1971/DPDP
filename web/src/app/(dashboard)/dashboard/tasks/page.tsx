import { TasksClient } from "@/components/dashboard/tasks-client";

export const metadata = {
  title: "Compliance Tasks | DPDP Ready",
  description: "Actionable remediation tasks for DPDP compliance across teams",
};

export default function TasksPage() {
  return <TasksClient />;
}
