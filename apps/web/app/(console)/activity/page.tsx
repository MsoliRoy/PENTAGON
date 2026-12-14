import { AuditFeed } from "@/components/audit-feed";

export const metadata = { title: "Activity" };

export default function ActivityPage() {
  return (
    <div className="page-stack">
      <div className="page-heading">
        <div>
          <div className="eyebrow">GOVERNANCE / ASSURANCE</div>
          <h1>Activity & audit</h1>
          <p>Review traceable workspace events, policy decisions and changes to executive work.</p>
        </div>
        <span className="status-badge status-success">Audit API connected</span>
      </div>
      <AuditFeed />
    </div>
  );
}
