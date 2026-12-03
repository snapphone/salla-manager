import { Users } from "lucide-react";
import { EmptyState } from "@/components/dashboard/empty-state";
import { PageHeading } from "@/components/dashboard/page-heading";

export default function TeamPage() {
  return (
    <>
      <PageHeading eyebrow="Administration" title="Team" description="Manage staff accounts, roles, and store assignments." />
      <EmptyState
        icon={Users}
        title="Team workspace foundation"
        description="Staff authentication and role-based access are active in the backend. The permission-aware team management interface is the next dashboard module."
      />
    </>
  );
}
