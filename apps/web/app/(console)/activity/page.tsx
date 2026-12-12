import { ModulePage } from "@/components/module-page";

export const metadata = { title: "Activity" };

export default function ActivityPage() {
  return (
    <ModulePage
      eyebrow="GOVERNANCE / ASSURANCE"
      title="Activity & audit"
      description="A traceable record of platform events, agent work, approvals and integration activity."
      icon="activity"
      status="Audit feed not connected"
      emptyTitle="No audit events are available in this workspace."
      emptyDescription="This view will be backed by append-only audit events with actor, workspace, resource, action, timestamp and execution outcome. No synthetic activity is displayed."
      nextStep="Deliver the audit event schema, append-only writer and scoped read API."
    />
  );
}
