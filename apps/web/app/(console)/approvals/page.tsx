import { Icon } from "@/components/icon";
import { ModulePage } from "@/components/module-page";

export const metadata = { title: "Approvals" };

export default function ApprovalsPage() {
  return (
    <ModulePage
      eyebrow="GOVERNANCE / HUMAN AUTHORITY"
      title="Approvals"
      description="Review actions that exceed pre-authorised autonomy or carry material consequences."
      icon="shield-check"
      status="Queue not connected"
      statusTone="warning"
      emptyTitle="The approval queue is not connected yet."
      emptyDescription="No action can be treated as approved merely because an agent recommends it. Approval requests, decision reasons, delegated authorities and immutable outcomes will be shown here once the governance service is implemented."
      nextStep="Implement approval policies, decision records and an immutable audit trail."
    >
      <div className="capability-row">
        <span><Icon name="check-circle" size={15} /> Human decision rights</span>
        <span><Icon name="check-circle" size={15} /> Policy thresholds</span>
        <span><Icon name="check-circle" size={15} /> Decision provenance</span>
      </div>
    </ModulePage>
  );
}
