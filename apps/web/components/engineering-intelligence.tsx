"use client";

import { useState } from "react";

import { Icon } from "@/components/icon";
import type { EngineeringMetrics } from "@/lib/engineering-types";

function fmt(value: number): string {
  return new Intl.NumberFormat("en-US", { maximumFractionDigits: 0 }).format(value);
}

function pct(value: number | null): string {
  return value === null ? "—" : value.toFixed(1) + "%";
}

function latency(value: number | null): string {
  return value === null ? "—" : fmt(Math.round(value)) + " ms";
}

function dayLabel(value: string): string {
  return new Intl.DateTimeFormat("en", { month: "short", day: "numeric" }).format(new Date(value + "T00:00:00"));
}

function MetricCard({ label, value, detail }: { label: string; value: string; detail: string }) {
  return (
    <article className="engineering-kpi">
      <div className="engineering-kpi-label">{label}</div>
      <strong className="engineering-kpi-value">{value}</strong>
      <div className="engineering-kpi-caption">{detail}</div>
    </article>
  );
}

export function EngineeringIntelligence({ initialMetrics }: { initialMetrics: EngineeringMetrics | null }) {
  const initialWindow = initialMetrics?.window_days === 7 || initialMetrics?.window_days === 90 ? initialMetrics.window_days : 30;
  const [metrics, setMetrics] = useState<EngineeringMetrics | null>(initialMetrics);
  const [days, setDays] = useState<7 | 30 | 90>(initialWindow);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  async function refresh(nextDays: 7 | 30 | 90 = days) {
    setLoading(true);
    setError("");
    try {
      const response = await fetch("/api/engineering/metrics?days=" + nextDays, { cache: "no-store" });
      if (!response.ok) {
        const body = await response.json().catch(() => ({})) as { detail?: string };
        throw new Error(body.detail ?? "Metrics request failed (" + response.status + ").");
      }
      setMetrics(await response.json() as EngineeringMetrics);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Engineering metrics could not be loaded.");
    } finally {
      setLoading(false);
    }
  }

  function changeWindow(value: string) {
    const next = Number(value);
    if (next !== 7 && next !== 30 && next !== 90) return;
    const selected = next as 7 | 30 | 90;
    setDays(selected);
    void refresh(selected);
  }

  const daily = metrics?.usage.daily.slice(-14) ?? [];
  const maxDaily = Math.max(1, ...daily.map((item) => item.total_tokens));

  return (
    <div className="page-stack engineering-intelligence">
      <header className="engineering-header">
        <div>
          <span className="eyebrow">GENERAL / ENGINEERING COMMAND</span>
          <h1>Engineering Intelligence</h1>
          <p>Evidence-led visibility into PENTAGON’s supervised agent runtime, model usage, delivery and operating capacity.</p>
        </div>
        <div className="engineering-controls">
          <label className="sr-only" htmlFor="engineering-window">Reporting window</label>
          <select id="engineering-window" value={days} onChange={(event) => changeWindow(event.target.value)} disabled={loading}>
            <option value={7}>Last 7 days</option>
            <option value={30}>Last 30 days</option>
            <option value={90}>Last 90 days</option>
          </select>
          <button type="button" onClick={() => void refresh()} disabled={loading}>
            <Icon name="refresh-cw" size={13} /> {loading ? "Refreshing…" : "Refresh"}
          </button>
        </div>
      </header>

      <div className="engineering-source-note">
        <strong>Measurement boundary.</strong> Figures come from workspace-scoped PENTAGON records. Token and latency values are worker-reported telemetry. USD inference cost is not calculated here; pricing and invoice reconciliation belong to Roy AI Platform / General Intelligence Index.
      </div>
      {error ? <div className="engineering-error" role="alert">{error}</div> : null}

      {!metrics ? (
        <div className="engineering-empty">Engineering metrics are unavailable for this workspace or your account lacks permission to read agent runtime records.</div>
      ) : (
        <>
          <div className="engineering-kpi-grid">
            <MetricCard label="Runs admitted" value={fmt(metrics.runs.total)} detail={fmt(metrics.runs.terminal) + " terminal · " + fmt(metrics.runs.running + metrics.runs.claimed + metrics.runs.queued + metrics.runs.awaiting_approval) + " awaiting or active"} />
            <MetricCard label="Run success rate" value={pct(metrics.runs.success_rate_pct)} detail={fmt(metrics.runs.succeeded) + " succeeded · " + fmt(metrics.runs.failed) + " failed"} />
            <MetricCard label="Model usage units" value={fmt(metrics.usage.total_tokens)} detail={fmt(metrics.usage.prompt_tokens) + " prompt · " + fmt(metrics.usage.completion_tokens) + " completion"} />
            <MetricCard label="Average model latency" value={latency(metrics.usage.average_latency_ms)} detail={fmt(metrics.usage.events) + " usage records · " + pct(metrics.usage.telemetry_coverage_pct) + " success telemetry coverage"} />
          </div>

          <div className="engineering-columns">
            <section className="engineering-card">
              <div className="engineering-card-heading"><div><span className="eyebrow">USAGE TREND</span><h2>Daily recorded token units</h2><p>Most recent 14 days in the selected window.</p></div><span className="engineering-chip">Worker reported</span></div>
              {daily.length ? (
                <div className="engineering-bar-list" aria-label="Daily token usage">
                  {daily.map((item) => (
                    <div className="engineering-bar-row" key={item.day}>
                      <span className="engineering-bar-day">{dayLabel(item.day)}</span>
                      <span className="engineering-bar-track"><span className="engineering-bar-fill" style={{ width: Math.max(1, (item.total_tokens / maxDaily) * 100).toFixed(1) + "%" }} /></span>
                      <span className="engineering-bar-value">{fmt(item.total_tokens)}</span>
                    </div>
                  ))}
                </div>
              ) : <div className="engineering-empty">No model-usage events have been recorded in this window.</div>}
            </section>

            <section className="engineering-card">
              <div className="engineering-card-heading"><div><span className="eyebrow">WORK DELIVERY</span><h2>Workspace task position</h2><p>Current backlog and delivery pressure.</p></div></div>
              <div className="engineering-status-grid">
                <div className="engineering-status"><strong>{fmt(metrics.tasks.planned)}</strong><span>Planned</span></div>
                <div className="engineering-status"><strong>{fmt(metrics.tasks.queued)}</strong><span>Queued</span></div>
                <div className="engineering-status"><strong>{fmt(metrics.tasks.in_progress)}</strong><span>In progress</span></div>
                <div className="engineering-status"><strong>{fmt(metrics.tasks.blocked)}</strong><span>Blocked</span></div>
                <div className="engineering-status"><strong>{fmt(metrics.tasks.completed_in_window)}</strong><span>Completed in window</span></div>
                <div className="engineering-status"><strong>{fmt(metrics.tasks.overdue)}</strong><span>Overdue</span></div>
              </div>
            </section>
          </div>

          <section className="engineering-card">
            <div className="engineering-card-heading"><div><span className="eyebrow">SPECIALIST PERFORMANCE</span><h2>Agent workforce</h2><p>{fmt(metrics.agents_active)} active of {fmt(metrics.agents_registered)} registered advisory agents.</p></div><span className="engineering-chip">No tool grants</span></div>
            {metrics.agents.length ? (
              <div className="engineering-table-wrap"><table className="engineering-table">
                <thead><tr><th>Specialist</th><th>Status</th><th>Runs</th><th>Success</th><th>Token units</th><th>Avg. latency</th></tr></thead>
                <tbody>{metrics.agents.map((agent) => <tr key={agent.agent_id}><td>{agent.name}</td><td>{agent.status.replaceAll("_", " ")}</td><td>{fmt(agent.runs)}</td><td>{pct(agent.success_rate_pct)}</td><td>{fmt(agent.total_tokens)}</td><td>{latency(agent.average_latency_ms)}</td></tr>)}</tbody>
              </table></div>
            ) : <div className="engineering-empty">No specialists are registered in this workspace.</div>}
          </section>

          <section className="engineering-card">
            <div className="engineering-card-heading"><div><span className="eyebrow">MODEL PROFILE USAGE</span><h2>Recorded provider and model activity</h2><p>Labels are sourced from PENTAGON’s existing run-usage ledger.</p></div></div>
            {metrics.usage.by_provider_model.length ? (
              <div className="engineering-table-wrap"><table className="engineering-table">
                <thead><tr><th>Provider</th><th>Model</th><th>Events</th><th>Prompt</th><th>Completion</th><th>Total</th><th>Avg. latency</th></tr></thead>
                <tbody>{metrics.usage.by_provider_model.map((item) => <tr key={item.provider + ":" + item.model}><td>{item.provider}</td><td>{item.model}</td><td>{fmt(item.events)}</td><td>{fmt(item.prompt_tokens)}</td><td>{fmt(item.completion_tokens)}</td><td>{fmt(item.total_tokens)}</td><td>{latency(item.average_latency_ms)}</td></tr>)}</tbody>
              </table></div>
            ) : <div className="engineering-empty">No provider/model usage records in this window.</div>}
            <p className="engineering-cost-note">Monetary spend is not calculated in PENTAGON. Do not infer USD cost from token counts; reconcile provider prices and invoices in Roy AI Platform / GII.</p>
          </section>

          <div className="engineering-columns">
            <section className="engineering-card">
              <div className="engineering-card-heading"><div><span className="eyebrow">MONTHLY GOVERNANCE</span><h2>Workspace usage capacity</h2></div><span className="engineering-chip">{metrics.budget.enabled ? "Enforced" : "Disabled"}</span></div>
              <div className="engineering-status-grid">
                <div className="engineering-status"><strong>{fmt(metrics.budget.remaining_tokens)}</strong><span>Remaining units</span></div>
                <div className="engineering-status"><strong>{fmt(metrics.budget.consumed_tokens)}</strong><span>Consumed</span></div>
                <div className="engineering-status"><strong>{fmt(metrics.budget.reserved_tokens)}</strong><span>Reserved</span></div>
                <div className="engineering-status"><strong>{fmt(metrics.budget.monthly_limit_tokens)}</strong><span>Monthly limit</span></div>
              </div>
              <p className="engineering-footnote">Quota period starts {metrics.budget.period_start}. These are conservative quota units, not provider invoice tokens.</p>
            </section>

            <section className="engineering-card">
              <div className="engineering-card-heading"><div><span className="eyebrow">DATA COVERAGE</span><h2>Evidence boundaries</h2></div></div>
              <div className="engineering-status-grid">
                <div className="engineering-status"><strong>{fmt(metrics.usage.events)}</strong><span>Usage events</span></div>
                <div className="engineering-status"><strong>{fmt(Object.values(metrics.usage.sources).reduce((sum, value) => sum + value, 0))}</strong><span>Worker-sourced events</span></div>
              </div>
              <p className="engineering-footnote">GitHub Actions, PR cycle time, release frequency and escaped-defect metrics are not connected yet. They require the governed read-only GitHub evidence integration.</p>
              <p className="engineering-footnote">Last aggregated at {new Date(metrics.generated_at).toLocaleString()}.</p>
            </section>
          </div>
        </>
      )}
    </div>
  );
}