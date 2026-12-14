import { ObjectivesWorkspace } from "@/components/objectives-workspace";

export const metadata = { title: "Objectives" };

export default function ObjectivesPage() {
  return (
    <div className="page-stack">
      <div className="page-heading">
        <div>
          <div className="eyebrow">INTELLIGENCE / PRIORITIES</div>
          <h1>Objectives</h1>
          <p>Translate executive intent into accountable outcomes, plans and governed work.</p>
        </div>
        <span className="status-badge status-success">Live workspace API</span>
      </div>
      <ObjectivesWorkspace />
    </div>
  );
}
