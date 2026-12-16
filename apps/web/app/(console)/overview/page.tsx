import Link from "next/link";

import { Icon } from "@/components/icon";
import { ExecutiveIntake } from "@/components/executive-intake";
import { getServerSession, getWorkspaceApiData } from "@/lib/server-api";
import type { Agent, ApprovalRequest, AuditEvent, Objective } from "@/lib/types";

const quickLinks = [
  { href: "/objectives", icon: "target" as const, title: "Objectives", detail: "Priorities and execution plans" },
  { href: "/agents", icon: "bot" as const, title: "Agent workforce", detail: "Specialist capabilities and registry" },
  { href: "/approvals", icon: "shield-check" as const, title: "Approvals", detail: "Consequential actions and controls" },
];

function metric(value: number | null): string {
  return value === null ? "—" : String(value);
}

export default async function OverviewPage() {
  const session = await getServerSession();
  const firstName = session?.user.display_name.split(/\s+/)[0] ?? "Executive";
  const [objectives, agents, approvals, events] = await Promise.all([
    getWorkspaceApiData<Objective[]>("objectives"),
    getWorkspaceApiData<Agent[]>("agents"),
    getWorkspaceApiData<ApprovalRequest[]>("approvals"),
    getWorkspaceApiData<AuditEvent[]>("audit/events?limit=5"),
  ]);
  const pendingApprovals = approvals?.filter((item) => item.status === "pending").length ?? null;
  const recentEvents = events?.slice(0, 4) ?? [];

  return (
    <div className="page-stack">
      <section className="hero-panel">
        <div className="hero-copy">
          <span className="eyebrow">EXECUTIVE DESK / MY DESK</span>
          <h1>Good to have you back,<br /><em>{firstName}.</em></h1>
          <p>Your command environment is ready. Review priorities, coordinate specialist intelligence and govern execution within your active workspace.</p>
          <div className="hero-footnote"><span className="hero-footnote-line" /> PRIVATE CONTEXT <b>•</b> VERIFIED WORKSPACE ACCESS</div>
        </div>
        <div className="hero-ornament" aria-hidden="true">
          <div className="orbit orbit-one" />
          <div className="orbit orbit-two" />
          <div className="orbit-core"><span>P</span></div>
          <div className="orbit-caption">CENTRAL<br />INTELLIGENCE</div>
        </div>
      </section>

      <ExecutiveIntake />

      <div className="section-heading">
        <div><span className="eyebrow">OPERATIONAL PULSE</span><h2>Workspace intelligence</h2></div>
        <span className="section-muted"><span className="status-dot" /> Server-verified data</span>
      </div>

      <div className="pulse-grid">
        <article className="pulse-card">
          <div className="pulse-card-top"><div className="pulse-icon"><Icon name="target" /></div><span>01 / PRIORITIES</span></div>
          <div className="pulse-value">{metric(objectives?.length ?? null)}</div>
          <h3>{objectives === null ? "Workspace not selected" : "Objectives recorded"}</h3>
          <p>{objectives === null ? "Select an authorised workspace to load live records." : "Objectives currently registered in this workspace."}</p>
          <Link href="/objectives" className="text-link">View objectives <Icon name="arrow-up-right" size={14} /></Link>
        </article>
        <article className="pulse-card">
          <div className="pulse-card-top"><div className="pulse-icon"><Icon name="bot" /></div><span>02 / WORKFORCE</span></div>
          <div className="pulse-value">{metric(agents?.length ?? null)}</div>
          <h3>{agents === null ? "Workspace not selected" : "Agents registered"}</h3>
          <p>Registry records only. No background worker execution is currently enabled.</p>
          <Link href="/agents" className="text-link">View workforce <Icon name="arrow-up-right" size={14} /></Link>
        </article>
        <article className="pulse-card">
          <div className="pulse-card-top"><div className="pulse-icon"><Icon name="shield-check" /></div><span>03 / GOVERNANCE</span></div>
          <div className="pulse-value">{metric(pendingApprovals)}</div>
          <h3>{approvals === null ? "Workspace not selected" : "Pending approvals"}</h3>
          <p>Approval decisions are recorded; approval alone does not execute an action.</p>
          <Link href="/approvals" className="text-link">Review controls <Icon name="arrow-up-right" size={14} /></Link>
        </article>
      </div>

      <div className="overview-lower-grid">
        <section className="surface-card lifecycle-card">
          <div className="surface-card-heading">
            <div><span className="eyebrow">AUTONOMY FRAMEWORK</span><h2>Execution, under control</h2></div>
            <span className="status-badge status-success">Governance baseline</span>
          </div>
          <div className="lifecycle">
            <div className="lifecycle-step"><span>01</span><div><strong>Observe</strong><small>Receive and interpret context</small></div></div>
            <div className="lifecycle-arrow">→</div>
            <div className="lifecycle-step"><span>02</span><div><strong>Recommend</strong><small>Prepare a grounded plan</small></div></div>
            <div className="lifecycle-arrow">→</div>
            <div className="lifecycle-step"><span>03</span><div><strong>Authorise</strong><small>Check policy and approval</small></div></div>
            <div className="lifecycle-arrow">→</div>
            <div className="lifecycle-step"><span>04</span><div><strong>Execute</strong><small>Verify and record outcomes</small></div></div>
          </div>
          <p className="policy-note"><Icon name="lock" size={15} /> Agents cannot elevate their own permissions. High-impact actions require human approval.</p>
        </section>

        <section className="surface-card quick-links-card">
          <div className="surface-card-heading"><div><span className="eyebrow">COMMAND SHORTCUTS</span><h2>Move to a module</h2></div></div>
          <div className="quick-links">
            {quickLinks.map((item) => (
              <Link href={item.href} key={item.href} className="quick-link">
                <span className="quick-link-icon"><Icon name={item.icon} /></span>
                <span><strong>{item.title}</strong><small>{item.detail}</small></span>
                <Icon name="chevron-right" size={16} />
              </Link>
            ))}
          </div>
        </section>
      </div>

      <section className="surface-card activity-preview">
        <div className="surface-card-heading">
          <div><span className="eyebrow">AUDIT TRAIL</span><h2>Recent activity</h2></div>
          <Link href="/activity" className="text-link">Open activity <Icon name="arrow-up-right" size={14} /></Link>
        </div>
        {recentEvents.length ? (
          <div className="overview-event-list">{recentEvents.map((event) => (
            <div className="overview-event" key={event.id}>
              <span className="overview-event-mark"><Icon name="activity" size={14} /></span>
              <div><strong>{event.event_type.replace(/\./g, " ")}</strong><small>{event.resource_type} · {new Date(event.created_at).toLocaleString()}</small></div>
            </div>
          ))}</div>
        ) : <div className="empty-activity"><div className="empty-activity-icon"><Icon name="clock" size={19} /></div><div><strong>{events === null ? "Select a workspace to load activity" : "No workspace events yet"}</strong><span>Verified actions and system events are listed here as they occur.</span></div></div>}
      </section>
    </div>
  );
}
