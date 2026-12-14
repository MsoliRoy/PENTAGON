import { Icon } from "@/components/icon";
import { ModulePage } from "@/components/module-page";

export const metadata = { title: "Integrations" };

export default function IntegrationsPage() {
  return (
    <ModulePage
      eyebrow="ECOSYSTEM / CONNECTIVITY"
      title="Integrations"
      description="Connect approved systems through scoped service identities and explicit data boundaries."
      icon="plug"
      status="Connection registry not connected"
      emptyTitle="No external connections are configured in this workspace."
      emptyDescription="The integration registry is not yet backed by an API. Planned system boundaries include OXCART for engineering execution, EVA for family-office operations, GitHub and approved model providers. No credentials are stored in the browser."
      nextStep="Implement integration records, secret references, scoped service identities and connection health checks."
    >
      <div className="capability-row">
        <span><Icon name="check-circle" size={15} /> Scoped credentials</span>
        <span><Icon name="check-circle" size={15} /> Health monitoring</span>
        <span><Icon name="check-circle" size={15} /> Data boundaries</span>
      </div>
    </ModulePage>
  );
}
