import { AgentRegistry } from "@/components/agent-registry";
import { RuntimeOperations } from "@/components/runtime-operations";

export const metadata = { title: "Agent workforce" };

export default function AgentsPage() {
  return (
    <div className="page-stack">
      <div className="page-heading">
        <div>
          <div className="eyebrow">INTELLIGENCE / SPECIALIST WORKFORCE</div>
          <h1>Agent workforce</h1>
          <p>Catalogue specialist agents, capability manifests and approved operating boundaries.</p>
        </div>
        <span className="status-badge status-warning">Advisory only</span>
      </div>
      <AgentRegistry />
      <RuntimeOperations />
    </div>
  );
}
