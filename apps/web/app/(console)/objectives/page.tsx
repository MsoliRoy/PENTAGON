import { Icon } from "@/components/icon";
import { ModulePage } from "@/components/module-page";

export const metadata = { title: "Objectives" };

export default function ObjectivesPage() {
  return (
    <ModulePage
      eyebrow="INTELLIGENCE / PRIORITIES"
      title="Objectives"
      description="Translate executive intent into accountable outcomes, plans and governed work."
      icon="target"
      status="API not connected"
      emptyTitle="The objective registry is not connected yet."
      emptyDescription="This workspace is ready for objective intake. Objective records, plans, ownership and task dependencies will appear here when the orchestration API is delivered."
      nextStep="Build the objective and task orchestration API with tenant-scoped persistence."
    >
      <div className="capability-row">
        <span><Icon name="check-circle" size={15} /> Objective ownership</span>
        <span><Icon name="check-circle" size={15} /> Milestone planning</span>
        <span><Icon name="check-circle" size={15} /> Dependency tracking</span>
      </div>
    </ModulePage>
  );
}
