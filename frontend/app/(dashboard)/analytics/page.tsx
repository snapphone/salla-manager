import { BarChart3 } from "lucide-react";
import { EmptyState } from "@/components/dashboard/empty-state";
import { PageHeading } from "@/components/dashboard/page-heading";

export default function AnalyticsPage() {
  return (
    <>
      <PageHeading eyebrow="Insights" title="Analytics" description="Consolidated reporting across selected stores." />
      <EmptyState
        icon={BarChart3}
        title="Reporting is not enabled yet"
        description="Analytics will be built on verified order and inventory records. No sales totals, trends, or forecasts are displayed until the reporting endpoints are implemented."
      />
    </>
  );
}
