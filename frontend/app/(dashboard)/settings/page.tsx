import { Settings } from "lucide-react";
import { EmptyState } from "@/components/dashboard/empty-state";
import { PageHeading } from "@/components/dashboard/page-heading";

export default function SettingsPage() {
  return (
    <>
      <PageHeading eyebrow="Administration" title="Settings" description="Configure platform preferences and store-specific settings." />
      <EmptyState
        icon={Settings}
        title="Settings interface is next"
        description="Store settings APIs are available. The dashboard settings interface will be added with validation and permission-aware controls."
      />
    </>
  );
}
