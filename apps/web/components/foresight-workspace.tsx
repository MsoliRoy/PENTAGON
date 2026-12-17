"use client";

import { useCallback, useEffect, useMemo, useState, type FormEvent } from "react";

import { Icon } from "@/components/icon";
import type {
  ActiveContext,
  ForesightScenario,
  ForesightScenarioVersion,
  ScenarioType,
  SimulationResult,
  SimulationRun,
  SimulationRunEvent,
} from "@/lib/types";

type ApiError = { detail?: string; message?: string };

const scenarioTypeLabels: Record<ScenarioType, string> = {
  trade: "Cross-border trade",
  "tax-investment": "Tax & investment",
};

const terminalStatuses: SimulationRun["status"][] = ["completed", "failed", "cancelled"];

function shortId(value: string): string {
  return value.length > 12 ? `${value.slice(0, 8)}…${value.slice(-4)}` : value;
}

function newIdempotencyKey(): string {
  return `ui-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 10)}`;
}

async function errorMessage(response: Response): Promise<string> {
  try {
    const body = (await response.json()) as ApiError;
    return body.detail ?? body.message ?? `Request failed (${response.status}).`;
  } catch {
    return `Request failed (${response.status}).`;
  }
}

export function ForesightWorkspace() {
  const [context, setContext] = useState<ActiveContext | null>(null);
  const [scenarios, setScenarios] = useState<ForesightScenario[]>([]);
  const [versions, setVersions] = useState<Record<string, ForesightScenarioVersion[]>>({});
  const [runs, setRuns] = useState<SimulationRun[]>([]);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState("");
  const [error, setError] = useState("");

  const [scenarioKey, setScenarioKey] = useState("");
  const [scenarioTitle, setScenarioTitle] = useState("");
  const [scenarioDescription, setScenarioDescription] = useState("");

  const [versionId, setVersionId] = useState("");
  const [seed, setSeed] = useState("42");
  const [steps, setSteps] = useState("12");
  const [idempotencyKey, setIdempotencyKey] = useState(newIdempotencyKey);

  const [selectedRunId, setSelectedRunId] = useState<string | null>(null);
  const [runEvents, setRunEvents] = useState<SimulationRunEvent[]>([]);
  const [runResult, setRunResult] = useState<SimulationResult | null>(null);
  const [detailsLoading, setDetailsLoading] = useState(false);

  const permissions = context?.permissions ?? [];
  const canManageScenarios = permissions.includes("foresight.scenario.manage");
  const canRequestRuns = permissions.includes("foresight.run.request");
  const canCancelRuns = permissions.includes("foresight.run.cancel");
  const canCancelAnyRun = context?.workspace_role === "owner" || context?.workspace_role === "admin";

  const publishedVersions = useMemo(
    () =>
      scenarios.flatMap((scenario) =>
        (versions[scenario.id] ?? [])
          .filter((version) => version.is_published)
          .map((version) => ({ scenario, version })),
      ),
    [scenarios, versions],
  );

  const selectedRun = runs.find((run) => run.id === selectedRunId) ?? null;

  const loadVersions = useCallback(async (scenarioId: string) => {
    const response = await fetch(`/api/foresight/scenarios/${scenarioId}/versions`, { cache: "no-store" });
    if (!response.ok) throw new Error(await errorMessage(response));
    return (await response.json()) as ForesightScenarioVersion[];
  }, []);

  const refresh = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const [contextResponse, scenariosResponse, runsResponse] = await Promise.all([
        fetch("/api/context", { cache: "no-store" }),
        fetch("/api/foresight/scenarios", { cache: "no-store" }),
        fetch("/api/foresight/runs", { cache: "no-store" }),
      ]);
      if (!contextResponse.ok) throw new Error(await errorMessage(contextResponse));
      if (!scenariosResponse.ok) throw new Error(await errorMessage(scenariosResponse));
      if (!runsResponse.ok) throw new Error(await errorMessage(runsResponse));
      const contextBody = (await contextResponse.json()) as { context: ActiveContext | null };
      const scenarioList = (await scenariosResponse.json()) as ForesightScenario[];
      const runList = (await runsResponse.json()) as SimulationRun[];
      setContext(contextBody.context);
      setScenarios(scenarioList);
      setRuns(runList);
      const versionEntries = await Promise.all(
        scenarioList.map(async (scenario) => [scenario.id, await loadVersions(scenario.id)] as const),
      );
      const versionMap: Record<string, ForesightScenarioVersion[]> = Object.fromEntries(versionEntries);
      setVersions(versionMap);
      setVersionId((current) => {
        if (current) return current;
        for (const [, scenarioVersions] of versionEntries) {
          const published = scenarioVersions.find((version) => version.is_published);
          if (published) return published.id;
        }
        return "";
      });
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Foresight workspace could not be loaded.");
    } finally {
      setLoading(false);
    }
  }, [loadVersions]);

  const inspectRun = useCallback(async (runId: string) => {
    setSelectedRunId(runId);
    setDetailsLoading(true);
    setRunEvents([]);
    setRunResult(null);
    try {
      const [eventsResponse, resultResponse] = await Promise.all([
        fetch(`/api/foresight/runs/${runId}/events`, { cache: "no-store" }),
        fetch(`/api/foresight/runs/${runId}/results`, { cache: "no-store" }),
      ]);
      if (eventsResponse.ok) {
        setRunEvents((await eventsResponse.json()) as SimulationRunEvent[]);
      }
      if (resultResponse.ok) {
        setRunResult((await resultResponse.json()) as SimulationResult);
      } else if (resultResponse.status !== 404) {
        throw new Error(await errorMessage(resultResponse));
      }
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Simulation run details could not be loaded.");
    } finally {
      setDetailsLoading(false);
    }
  }, []);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  async function createScenario(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSaving("scenario");
    setError("");
    try {
      const response = await fetch("/api/foresight/scenarios", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          scenario_key: scenarioKey.trim(),
          title: scenarioTitle.trim(),
          description: scenarioDescription.trim(),
        }),
      });
      if (!response.ok) throw new Error(await errorMessage(response));
      const created = (await response.json()) as ForesightScenario;
      setScenarios((current) => [created, ...current]);
      setVersions((current) => ({ ...current, [created.id]: [] }));
      setScenarioKey("");
      setScenarioTitle("");
      setScenarioDescription("");
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Scenario could not be created.");
    } finally {
      setSaving("");
    }
  }

  async function publishVersion(scenario: ForesightScenario, scenarioType: ScenarioType) {
    setSaving(`version:${scenario.id}:${scenarioType}`);
    setError("");
    try {
      const response = await fetch(`/api/foresight/scenarios/${scenario.id}/versions`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ scenario_type: scenarioType, specification: {} }),
      });
      if (!response.ok) throw new Error(await errorMessage(response));
      const created = (await response.json()) as ForesightScenarioVersion;
      setVersions((current) => ({
        ...current,
        [scenario.id]: [created, ...(current[scenario.id] ?? [])],
      }));
      setScenarios((current) =>
        current.map((item) => (item.id === scenario.id ? { ...item, status: "published" } : item)),
      );
      setVersionId((current) => current || created.id);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Scenario version could not be published.");
    } finally {
      setSaving("");
    }
  }

  async function requestRun(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSaving("run");
    setError("");
    try {
      const response = await fetch("/api/foresight/runs", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          scenario_version_id: versionId,
          idempotency_key: idempotencyKey.trim(),
          seed: Number(seed),
          steps: Number(steps),
        }),
      });
      if (!response.ok) throw new Error(await errorMessage(response));
      const created = (await response.json()) as SimulationRun;
      setRuns((current) => [created, ...current.filter((run) => run.id !== created.id)]);
      setIdempotencyKey(newIdempotencyKey());
      await inspectRun(created.id);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Simulation run could not be requested.");
    } finally {
      setSaving("");
    }
  }

  async function cancelRun(run: SimulationRun) {
    setSaving(`cancel:${run.id}`);
    setError("");
    try {
      const response = await fetch(`/api/foresight/runs/${run.id}/cancel`, { method: "POST" });
      if (!response.ok) throw new Error(await errorMessage(response));
      const updated = (await response.json()) as SimulationRun;
      setRuns((current) => current.map((item) => (item.id === updated.id ? updated : item)));
      if (selectedRunId === updated.id) await inspectRun(updated.id);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Simulation run could not be cancelled.");
    } finally {
      setSaving("");
    }
  }

  function canCancel(run: SimulationRun): boolean {
    if (!canCancelRuns || terminalStatuses.includes(run.status) || run.status === "cancelling") {
      return false;
    }
    if (run.status === "reconciliation_required") return false;
    return run.requested_by === context?.user_id || canCancelAnyRun;
  }

  return (
    <div className="workspace-module">
      <div className="governance-notice">
        <Icon name="lock" size={17} />
        <div>
          <strong>Synthetic, approval-gated simulation</strong>
          <span>Mesa scenarios run only on built-in synthetic defaults with no external data or model calls. Every run request creates an approval gate before a worker can claim it, and results are deterministic for the recorded seed and steps.</span>
        </div>
      </div>

      {canManageScenarios ? (
        <form className="module-create-form" onSubmit={createScenario}>
          <div className="module-form-heading">
            <div><span className="eyebrow">SCENARIO DESIGN</span><h2>Create a scenario</h2></div>
            <span className="form-side-note">Synthetic boundaries only</span>
          </div>
          <div className="form-fields agent-form-grid">
            <label><span>Scenario key</span><input value={scenarioKey} onChange={(event) => setScenarioKey(event.target.value.toLowerCase().replace(/\s+/g, "-"))} placeholder="trade-corridor-2026" pattern="^[a-z][a-z0-9-]*$" minLength={3} maxLength={80} required /></label>
            <label><span>Title</span><input value={scenarioTitle} onChange={(event) => setScenarioTitle(event.target.value)} placeholder="Trade corridor stress scenario" minLength={3} maxLength={200} required /></label>
            <label className="agent-field-wide"><span>Description</span><input value={scenarioDescription} onChange={(event) => setScenarioDescription(event.target.value)} placeholder="Question, scope and decision this scenario informs" maxLength={4000} /></label>
            <div className="agent-submit"><button className="primary-action" type="submit" disabled={saving === "scenario"}><Icon name="plus" size={15} /> {saving === "scenario" ? "Creating…" : "Create scenario"}</button></div>
          </div>
        </form>
      ) : (
        <div className="governance-notice">
          <Icon name="lock" size={17} />
          <div><strong>Scenario design restricted</strong><span>Your workspace role can review scenarios and runs but cannot create scenarios or publish versions.</span></div>
        </div>
      )}

      {error ? <div className="inline-error" role="alert">{error}</div> : null}

      <div className="module-list-heading">
        <div><span className="eyebrow">SCENARIO LIBRARY</span><h2>Scenarios <span className="count-chip">{scenarios.length}</span></h2></div>
        <button className="quiet-action" type="button" onClick={() => void refresh()} disabled={loading}><Icon name="clock" size={14} /> Refresh</button>
      </div>
      {loading ? <div className="module-loading">Loading foresight workspace…</div> : null}
      {!loading && scenarios.length === 0 ? <div className="module-empty-state"><Icon name="sparkles" size={25} /><strong>No scenarios defined</strong><span>Create a scenario, publish a built-in version and request an approval-gated simulation run.</span></div> : null}
      <div className="agent-grid">
        {scenarios.map((scenario) => {
          const scenarioVersions = versions[scenario.id] ?? [];
          return (
            <article className="agent-card" key={scenario.id}>
              <div className="agent-card-top"><div className="agent-avatar"><Icon name="sparkles" size={20} /></div><span className={`state-pill state-${scenario.status}`}>{scenario.status}</span></div>
              <h3>{scenario.title}</h3>
              <span className="agent-key">{scenario.scenario_key}</span>
              {scenario.description ? <p>{scenario.description}</p> : null}
              <div className="agent-requested-tools">
                {scenarioVersions.length === 0
                  ? "No published versions yet"
                  : scenarioVersions.map((version) => `v${version.version} · ${scenarioTypeLabels[version.scenario_type]}`).join(" · ")}
              </div>
              {canManageScenarios ? (
                <div className="agent-card-actions">
                  <button className="quiet-action" type="button" onClick={() => void publishVersion(scenario, "trade")} disabled={saving.startsWith(`version:${scenario.id}`)}>
                    Publish trade version
                  </button>
                  <button className="quiet-action" type="button" onClick={() => void publishVersion(scenario, "tax-investment")} disabled={saving.startsWith(`version:${scenario.id}`)}>
                    Publish tax-investment version
                  </button>
                </div>
              ) : null}
            </article>
          );
        })}
      </div>

      {canRequestRuns ? (
        <form className="module-create-form" onSubmit={requestRun}>
          <div className="module-form-heading">
            <div><span className="eyebrow">SIMULATION REQUEST</span><h2>Request a bounded run</h2></div>
            <span className="form-side-note">Approval required before execution</span>
          </div>
          <div className="form-fields agent-form-grid">
            <label className="agent-field-wide"><span>Published scenario version</span>
              <select value={versionId} onChange={(event) => setVersionId(event.target.value)} required>
                <option value="">Select a published version</option>
                {publishedVersions.map(({ scenario, version }) => (
                  <option key={version.id} value={version.id}>
                    {scenario.title} · v{version.version} · {scenarioTypeLabels[version.scenario_type]}
                  </option>
                ))}
              </select>
            </label>
            <label><span>Seed</span><input type="number" min={0} max={2147483647} value={seed} onChange={(event) => setSeed(event.target.value)} required /></label>
            <label><span>Steps <small>1–1000</small></span><input type="number" min={1} max={1000} value={steps} onChange={(event) => setSteps(event.target.value)} required /></label>
            <label className="agent-field-wide"><span>Idempotency key</span><input value={idempotencyKey} onChange={(event) => setIdempotencyKey(event.target.value)} pattern="^[A-Za-z0-9._:-]+$" minLength={8} maxLength={128} required /></label>
            <div className="agent-submit"><button className="primary-action" type="submit" disabled={saving === "run" || !versionId}><Icon name="target" size={15} /> {saving === "run" ? "Requesting…" : "Request run approval"}</button></div>
          </div>
        </form>
      ) : (
        <div className="governance-notice">
          <Icon name="lock" size={17} />
          <div><strong>Run requests restricted</strong><span>Your workspace role can inspect simulation runs but cannot request new ones.</span></div>
        </div>
      )}

      <div className="module-list-heading">
        <div><span className="eyebrow">RUN LEDGER</span><h2>Simulation runs <span className="count-chip">{runs.length}</span></h2></div>
      </div>
      {!loading && runs.length === 0 ? <div className="module-empty-state"><Icon name="activity" size={25} /><strong>No simulation runs requested</strong><span>Request a run from a published scenario version to open an approval gate.</span></div> : null}
      <div className="audit-list">
        {runs.map((run) => {
          const scenario = scenarios.find((item) => item.id === run.scenario_id);
          return (
            <article className="audit-row" key={run.id}>
              <div className="audit-mark"><Icon name="activity" size={15} /></div>
              <div className="audit-event-copy">
                <strong>{scenario?.title ?? `Scenario ${shortId(run.scenario_id)}`}</strong>
                <span>{run.scenario_type} · seed {run.seed} · {run.steps} steps · attempt {run.attempt_count}/{run.max_attempts}</span>
                <small>Run {shortId(run.id)} · {new Date(run.created_at).toLocaleString()} · <span className={`state-pill state-${run.status}`}>{run.status.replaceAll("_", " ")}</span></small>
                {run.last_error_message ? <small>{run.last_error_code}: {run.last_error_message}</small> : null}
              </div>
              <div className="agent-card-actions">
                <button className="quiet-action" type="button" onClick={() => void inspectRun(run.id)}>Inspect</button>
                {canCancel(run) ? <button className="quiet-action quiet-danger" type="button" onClick={() => void cancelRun(run)} disabled={saving === `cancel:${run.id}`}>{saving === `cancel:${run.id}` ? "Cancelling…" : "Cancel run"}</button> : null}
              </div>
            </article>
          );
        })}
      </div>

      {selectedRun ? (
        <section className="surface-card settings-section">
          <div className="surface-card-heading">
            <div>
              <span className="eyebrow">RUN PROVENANCE</span>
              <h2>{selectedRun.status.replaceAll("_", " ")} · {shortId(selectedRun.id)}</h2>
            </div>
            <div className="settings-icon"><Icon name="layers" /></div>
          </div>
          <div className="settings-details">
            <div><span>Scenario type</span><strong>{selectedRun.scenario_type}</strong></div>
            <div><span>Seed / steps</span><strong>{selectedRun.seed} / {selectedRun.steps}</strong></div>
            <div><span>Manifest hash</span><strong className="monospace">{shortId(selectedRun.manifest_hash)}</strong></div>
            <div><span>Approval request</span><strong className="monospace">{selectedRun.approval_request_id ? shortId(selectedRun.approval_request_id) : "—"}</strong></div>
          </div>
          {detailsLoading ? <div className="module-loading">Loading run events and result…</div> : null}
          {!detailsLoading && runEvents.length > 0 ? (
            <div className="audit-list">
              {runEvents.map((item) => (
                <article className="audit-row" key={item.id}>
                  <div className="audit-mark"><Icon name="clock" size={15} /></div>
                  <div className="audit-event-copy">
                    <strong>{item.event_type.replaceAll("_", " ")}</strong>
                    <span>Attempt {item.attempt_generation} · sequence {item.sequence}</span>
                    <small>{new Date(item.created_at).toLocaleString()}</small>
                  </div>
                  <details className="audit-metadata"><summary>Payload</summary><pre>{JSON.stringify(item.payload, null, 2)}</pre></details>
                </article>
              ))}
            </div>
          ) : null}
          {!detailsLoading && runEvents.length === 0 && !runResult ? <p className="form-footnote">No run events or accepted result recorded yet.</p> : null}
          {runResult ? (
            <details className="audit-metadata" open>
              <summary>Accepted result · {runResult.result_hash.slice(0, 12)}</summary>
              <pre>{JSON.stringify(runResult.result_payload, null, 2)}</pre>
            </details>
          ) : null}
        </section>
      ) : null}
    </div>
  );
}
