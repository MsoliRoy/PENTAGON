"use client";

import { useCallback, useEffect, useState, type FormEvent } from "react";

type Budget = {
  enabled: boolean;
  monthly_limit_tokens: number;
  period_start: string;
  reserved_tokens: number;
  consumed_tokens: number;
  remaining_tokens: number;
};

async function responseError(response: Response): Promise<string> {
  const body = await response.json().catch(() => ({})) as { detail?: string };
  return body.detail ?? "Workspace budget request failed (" + response.status + ").";
}

export function TokenBudgetManager({ canManage }: { canManage: boolean }) {
  const [budget, setBudget] = useState<Budget | null>(null);
  const [limit, setLimit] = useState("1000000");
  const [enabled, setEnabled] = useState(true);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");

  const load = useCallback(async () => {
    try {
      const response = await fetch("/api/runtime/budget", { cache: "no-store" });
      if (!response.ok) throw new Error(await responseError(response));
      const result = await response.json() as Budget;
      setBudget(result);
      setLimit(String(result.monthly_limit_tokens));
      setEnabled(result.enabled);
      setError("");
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Workspace token budget could not be loaded.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { void load(); }, [load]);

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSaving(true);
    setError("");
    setMessage("");
    try {
      const response = await fetch("/api/runtime/budget", {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ enabled, monthly_limit_tokens: Number(limit) }),
      });
      if (!response.ok) throw new Error(await responseError(response));
      const result = await response.json() as Budget;
      setBudget(result);
      setMessage("Workspace monthly token budget updated.");
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Workspace token budget could not be saved.");
    } finally {
      setSaving(false);
    }
  }

  return (
    <section className="runtime-form token-budget-panel">
      <div className="module-form-heading">
        <div><span className="eyebrow">USAGE GOVERNANCE</span><h3>Monthly workspace token budget</h3></div>
        {budget ? <span className="form-side-note">{budget.enabled ? "Enforced" : "Disabled"}</span> : null}
      </div>
      {loading ? <p className="form-footnote">Loading workspace budget…</p> : null}
      {error ? <p className="inline-error" role="alert">{error}</p> : null}
      {budget ? (
        <>
          <div className="token-budget-stats">
            <div><strong>{budget.remaining_tokens.toLocaleString()}</strong><span>Remaining units</span></div>
            <div><strong>{budget.reserved_tokens.toLocaleString()}</strong><span>Reserved</span></div>
            <div><strong>{budget.consumed_tokens.toLocaleString()}</strong><span>Consumed</span></div>
          </div>
          <p className="form-footnote">Period starts {new Date(budget.period_start + "T00:00:00Z").toLocaleDateString()}. These are conservative token units, not USD spend or provider invoices.</p>
          {canManage ? (
            <form onSubmit={save} className="token-budget-form">
              <label><span>Monthly token-unit ceiling (10,000–1,000,000,000)</span>
                <input type="number" min={10000} max={1000000000} step={1000} value={limit} onChange={(event) => setLimit(event.target.value)} required />
              </label>
              <label className="token-budget-toggle">
                <input type="checkbox" checked={enabled} onChange={(event) => setEnabled(event.target.checked)} />
                <span>Enforce workspace quota at run admission</span>
              </label>
              <div className="runtime-form-actions">
                <button className="secondary-action" type="submit" disabled={saving || !Number.isInteger(Number(limit)) || Number(limit) < 10000 || Number(limit) > 1000000000}>{saving ? "Saving…" : "Save token budget"}</button>
                <button className="quiet-action" type="button" onClick={() => void load()} disabled={saving}>Refresh</button>
              </div>
            </form>
          ) : null}
        </>
      ) : null}
      {message ? <p className="passkey-message" role="status">{message}</p> : null}
    </section>
  );
}
