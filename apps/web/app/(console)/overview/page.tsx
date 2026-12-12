import Link from "next/link";

import { Icon } from "@/components/icon";
import { getServerSession } from "@/lib/server-api";

const quickLinks = [
  { href: "/objectives", icon: "target" as const, title: "Objectives", detail: "Priorities and execution plans" },
  { href: "/agents", icon: "bot" as const, title: "Agent workforce", detail: "Specialist capabilities and runs" },
  { href: "/approvals", icon: "shield-check" as const, title: "Approvals", detail: "Consequential actions and controls" },
];

export default async function OverviewPage() {
  const session = await getServerSession();
  const firstName = session?.user.display_name.split(/\s+/)[0] ?? "Executive";

  return (
    <div className="page-stack">
      <section className="hero-panel">
        <div className="hero-copy">
          <span className="eyebrow">PERSONAL EXECUTIVE INTELLIGENCE</span>
          <h1>Good to have you back,<br /><em>{firstName}.</em></h1>
          <p>Your command environment is ready. Select an authorised workspace to review priorities, coordinate intelligence and govern execution.</p>
          <div className="hero-footnote"><span className="hero-footnote-line" /> PRIVATE CONTEXT <b>•</b> GOVERNED ACCESS</div>
        </div>
        <div className="hero-ornament" aria-hidden="true">
          <div className="orbit orbit-one" />
          <div className="orbit orbit-two" />
          <div className="orbit-core"><span>P</span></div>
          <div className="orbit-caption">CENTRAL<br />INTELLIGENCE</div>
        </div>
      </section>

      <div className="section-heading">
        <div><span className="eyebrow">OPERATIONAL PULSE</span><h2>Workspace intelligence</h2></div>
        <span className="section-muted"><span className="status-dot" /> Live context verification</span>
      </div>

      <div className="pulse-grid">
        <article className="pulse-card">
          <div className="pulse-card-top"><div className="pulse-icon"><Icon name="target" /></div><span>01 / PRIORITIES</span></div>
          <div className="pulse-value">—</div>
          <h3>No objectives recorded</h3>
          <p>The objective registry has not been connected to this workspace.</p>
          <Link href="/objectives" className="text-link">View objectives <Icon name="arrow-up-right" size={14} /></Link>
        </article>
        <article className="pulse-card">
          <div className="pulse-card-top"><div className="pulse-icon"><Icon name="bot" /></div><span>02 / WORKFORCE</span></div>
          <div className="pulse-value">—</div>
          <h3>No agent runs recorded</h3>
          <p>Agent activity will appear when the governed runtime is enabled.</p>
          <Link href="/agents" className="text-link">View workforce <Icon name="arrow-up-right" size={14} /></Link>
        </article>
        <article className="pulse-card">
          <div className="pulse-card-top"><div className="pulse-icon"><Icon name="shield-check" /></div><span>03 / GOVERNANCE</span></div>
          <div className="pulse-value">—</div>
          <h3>No approval queue connected</h3>
          <p>Consequential execution remains approval-gated by platform policy.</p>
          <Link href="/approvals" className="text-link">Review controls <Icon name="arrow-up-right" size={14} /></Link>
        </article>
      </div>

      <div className="overview-lower-grid">
        <section className="surface-card lifecycle-card">
          <div className="surface-card-heading">
            <div><span className="eyebrow">AUTONOMY FRAMEWORK</span><h2>Execution, under control</h2></div>
            <span className="status-badge status-success">Policy baseline</span>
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
        <div className="empty-activity">
          <div className="empty-activity-icon"><Icon name="clock" size={19} /></div>
          <div><strong>No workspace events yet</strong><span>Verified actions and system events will be listed here once the audit stream is connected.</span></div>
        </div>
      </section>
    </div>
  );
}
