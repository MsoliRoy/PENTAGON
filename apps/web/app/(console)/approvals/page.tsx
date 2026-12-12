import { ApprovalCentre } from "@/components/approval-centre";

export const metadata = { title: "Approvals" };

export default function ApprovalsPage() {
  return (
    <div className="page-stack">
      <div className="page-heading">
        <div>
          <div className="eyebrow">GOVERNANCE / HUMAN AUTHORITY</div>
          <h1>Approvals</h1>
          <p>Control actions that exceed pre-authorised autonomy or carry material consequences.</p>
        </div>
        <span className="status-badge status-success">Policy enforced</span>
      </div>
      <ApprovalCentre />
    </div>
  );
}
