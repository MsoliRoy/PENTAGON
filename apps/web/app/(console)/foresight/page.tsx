import { ForesightWorkspace } from "@/components/foresight-workspace";

export const metadata = { title: "Foresight" };

export default function ForesightPage() {
  return (
    <div className="page-stack">
      <div className="page-heading">
        <div>
          <div className="eyebrow">INTELLIGENCE / SCENARIO SIMULATION</div>
          <h1>Foresight</h1>
          <p>Define synthetic scenarios, publish versioned models and inspect approval-gated deterministic simulation runs.</p>
        </div>
        <span className="status-badge status-warning">Synthetic only</span>
      </div>
      <ForesightWorkspace />
    </div>
  );
}
