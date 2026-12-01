import { getServerSession } from "next-auth/next";
import { notFound } from "next/navigation";
import { authOptions } from "@/lib/auth";
import { DataSourceService } from "@/lib/services/data-source-service";
import { DataSourceDetail } from "@/components/data-sources/data-source-detail";

export const metadata = {
  title: "Data Source Detail | DPDP Ready",
  description: "View data source scan status, celery job lifecycle, and discovery findings",
};

export default async function DataSourceDetailPage({
  params,
}: {
  params: { id: string };
}) {
  const session = await getServerSession(authOptions);
  if (!session?.user?.companyId) {
    notFound();
  }

  const { dataSource, scanJobs } = await DataSourceService.getDataSourceWithJobs(
    session.user.companyId,
    params.id
  );

  if (!dataSource) {
    notFound();
  }

  return (
    <DataSourceDetail
      initialDataSource={dataSource}
      initialScanJobs={scanJobs}
      userRole={session.user.role || "MEMBER"}
    />
  );
}
