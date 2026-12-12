import { Icon } from "@/components/icon";
import { ModulePage } from "@/components/module-page";

export const metadata = { title: "Agent workforce" };

export default function AgentsPage() {
  return (
    <ModulePage
      eyebrow="INTELLIGENCE / SPECIALIST WORKFORCE"
      title="Agent workforce"
      description="A governed register of specialist agents, capabilities, assigned work and verified execution."
      icon="bot"
      status="Runtime not connected"
      emptyTitle="No agents are registered in this workspace."
      emptyDescription="The agent registry will list each specialist's version, capability scope, approved tools, execution limits, health and evaluation history. No background agent execution is active from this screen."
      nextStep="Implement agent registration, capability manifests and policy-bounded run lifecycle."
    >
      <div className="capability-row">
        <span><Icon name="check-circle" size={15} /> Explicit tool grants</span>
        <span><Icon name="check-circle" size={15} /> Bounded execution</span>
        <span><Icon name="check-circle" size={15} /> Evaluation history</span>
      </div>
    </ModulePage>
  );
}
