import { Activity } from "lucide-react";
import { EmptyState } from "@/components/dashboard/empty-state";
import { PageHeading } from "@/components/dashboard/page-heading";

export default function ActivityPage() {
  return (
    <>
      <PageHeading eyebrow="Administration" title="Activity logs" description="Review staff actions and store-level operational events." />
      <EmptyState
        icon={Activity}
        title="Activity log viewer is next"
        description="Audit events are recorded by the backend. The filtered activity timeline will be connected after the team and store administration screens."
      />
    </>
  );
}
