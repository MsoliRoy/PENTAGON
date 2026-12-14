"use client";

import { useCallback, useEffect, useMemo, useState, type FormEvent } from "react";

import { Icon } from "@/components/icon";
import { TokenBudgetManager } from "@/components/token-budget-manager";
import type {
  ActiveContext,
  Agent,
  AgentRun,
  AgentRunEvent,
  Task,
  WorkerCredential,
  WorkerCredentialCreated,
} from "@/lib/types";

type ApiError = { detail?: string; message?: string };

async function errorMessage(response: Response): Promise<string> {
  try {
    const body = (await response.json()) as ApiError;
    return body.detail ?? body.message ?? "Request failed (" + response.status + ").";
  } catch {
    return "Request failed (" + response.status + ").";
  }
}

function shortId(value: string): string {
  return value.slice(0, 8) + "…" + value.slice(-4);
}

function niceStatus(value: string): string {
  return value.replaceAll("_", " ");
}

function usageSummary(payload: Record<string, unknown> | null): string | null {
  if (!payload) return null;
  const usageValue = payload.usage;
  if (!usageValue || typeof usageValue !== "object" || Array.isArray(usageValue)) return null;
  const usage = usageValue as Record<string, unknown>;
  const promptTokens = usage.prompt_tokens;
  const completionTokens = usage.completion_tokens;
  const latency = payload.latency_ms;
  if (
    typeof promptTokens !== "number" ||
    typeof completionTokens !== "number" ||
    typeof latency !== "number" ||
    !Number.isFinite(promptTokens) ||
    !Number.isFinite(completionTokens) ||
    !Number.isFinite(latency)
  ) return null;
  const provider = typeof payload.provider === "string" ? payload.provider : "model";
  const model = typeof payload.model === "string" ? payload.model : "unknown";
  return provider + " / " + model +
    " · " + promptTokens.toLocaleString() + " prompt tokens" +
    " · " + completionTokens.toLocaleString() + " completion tokens" +
    " · " + latency.toLocaleString() + " ms";
}

export function RuntimeOperations() {
  const [context, setContext] = useState<ActiveContext | null>(null);
  const [agents, setAgents] = useState<Agent[]>([]);
  const [tasks, setTasks] = useState<Task[]>([]);
  const [runs, setRuns] = useState<AgentRun[]>([]);
  const [workers, setWorkers] = useState<WorkerCredential[]>([]);
  const [events, setEvents] = useState<Record<string, AgentRunEvent[]>>({});
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState("");
  const [error, setError] = useState("");

  const [assignTaskId, setAssignTaskId] = useState("");
  const [assignAgentId, setAssignAgentId] = useState("");
  const [runTaskId, setRunTaskId] = useState("");
  const [runAgentId, setRunAgentId] = useState("");
  const [instruction, setInstruction] = useState("");

  const [workerName, setWorkerName] = useState("Primary isolated worker");
  const [newWorkerToken, setNewWorkerToken] = useState("");
  const [newWorkerName, setNewWorkerName] = useState("");
  const [copied, setCopied] = useState(false);

  const canReadRuns = context?.permissions.includes("agent.run.read") ?? false;
  const canRequestRuns = context?.permissions.includes("agent.run.request") ?? false;
  const canCancelRuns = context?.permissions.includes("agent.run.cancel") ?? false;
  const canManageWorkers = context?.permissions.includes("agent.run.worker_manage") ?? false;
  const canAssignTasks = context?.permissions.includes("task.assign") ?? false;

  const activeAgents = useMemo(
    () => agents.filter((agent) => agent.status === "active" && agent.execution_mode === "advisory" && agent.tool_grants.length === 0),
    [agents],
  );
  const assignableTasks = useMemo(
    () => tasks.filter((task) => task.status !== "completed" && task.status !== "cancelled"),
    [tasks],
  );
  const runnableTasks = useMemo(
    () => tasks.filter((task) => task.assigned_agent_id && task.status !== "completed" && task.status !== "cancelled"),
    [tasks],
  );

  const refresh = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const responses = await Promise.all([
        fetch("/api/context", { cache: "no-store" }),
        fetch("/api/agents", { cache: "no-store" }),
        fetch("/api/tasks", { cache: "no-store" }),
        fetch("/api/runtime/runs", { cache: "no-store" }),
      ]);
      const contextResponse = responses[0];
      const agentsResponse = responses[1];
      const tasksResponse = responses[2];
      const runsResponse = responses[3];

      if (!contextResponse.ok) throw new Error(await errorMessage(contextResponse));
      const contextBody = (await contextResponse.json()) as { context: ActiveContext | null };
      setContext(contextBody.context);

      if (!agentsResponse.ok) throw new Error(await errorMessage(agentsResponse));
      setAgents((await agentsResponse.json()) as Agent[]);
      if (!tasksResponse.ok) throw new Error(await errorMessage(tasksResponse));
      setTasks((await tasksResponse.json()) as Task[]);

      if (runsResponse.ok) setRuns((await runsResponse.json()) as AgentRun[]);
      else if (runsResponse.status === 403) setRuns([]);
      else throw new Error(await errorMessage(runsResponse));

      const workerPermission = contextBody.context?.permissions.includes("agent.run.worker_manage") ?? false;
      if (workerPermission) {
        const workerResponse = await fetch("/api/runtime/workers", { cache: "no-store" });
        if (workerResponse.ok) setWorkers((await workerResponse.json()) as WorkerCredential[]);
        else if (workerResponse.status === 403) setWorkers([]);
        else throw new Error(await errorMessage(workerResponse));
      } else {
        setWorkers([]);
      }
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Runtime control plane could not be loaded.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { void refresh(); }, [refresh]);

  async function assignTask(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!assignTaskId || !assignAgentId) return;
    setSaving("assign");
    setError("");
    try {
      const response = await fetch("/api/tasks/" + assignTaskId, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ assigned_agent_id: assignAgentId, assigned_user_id: null }),
      });
      if (!response.ok) throw new Error(await errorMessage(response));
      const updated = (await response.json()) as Task;
      setTasks((current) => current.map((task) => task.id === updated.id ? updated : task));
      setRunTaskId(updated.id);
      setRunAgentId(assignAgentId);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Task assignment failed.");
    } finally {
      setSaving("");
    }
  }

  async function requestRun(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!runTaskId || !runAgentId || instruction.trim().length < 10) return;
    const task = tasks.find((item) => item.id === runTaskId);
    if (!task || task.assigned_agent_id !== runAgentId) {
      setError("Assign this task to the selected active agent before requesting a run.");
      return;
    }
    setSaving("run");
    setError("");
    try {
      const response = await fetch("/api/runtime/runs", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          task_id: runTaskId,
          agent_id: runAgentId,
          idempotency_key: "ui-" + crypto.randomUUID(),
          input_payload: { instruction: instruction.trim() },
        }),
      });
      if (!response.ok) throw new Error(await errorMessage(response));
      const created = (await response.json()) as AgentRun;
      setRuns((current) => [created, ...current.filter((item) => item.id !== created.id)]);
      setInstruction("");
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Run request failed.");
    } finally {
      setSaving("");
    }
  }

  async function loadEvents(runId: string) {
    setSaving("events:" + runId);
    try {
      const response = await fetch("/api/runtime/runs/" + runId + "/events", { cache: "no-store" });
      if (!response.ok) throw new Error(await errorMessage(response));
      const result = (await response.json()) as AgentRunEvent[];
      setEvents((current) => ({ ...current, [runId]: result }));
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Run events could not be loaded.");
    } finally {
      setSaving("");
    }
  }

  async function cancelRun(run: AgentRun) {
    setSaving(run.id);
    setError("");
    try {
      const response = await fetch("/api/runtime/runs/" + run.id + "/cancel", { method: "POST" });
      if (!response.ok) throw new Error(await errorMessage(response));
      const updated = (await response.json()) as AgentRun;
      setRuns((current) => current.map((item) => item.id === updated.id ? updated : item));
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Run cancellation failed.");
    } finally {
      setSaving("");
    }
  }

  async function createWorker(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSaving("worker:new");
    setError("");
    try {
      const response = await fetch("/api/runtime/workers", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ name: workerName.trim() }),
      });
      if (!response.ok) throw new Error(await errorMessage(response));
      const created = (await response.json()) as WorkerCredentialCreated;
      setNewWorkerToken(created.token);
      setNewWorkerName(created.name);
      setCopied(false);
      setWorkers((current) => [{ ...created }, ...current]);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Worker credential could not be created.");
    } finally {
      setSaving("");
    }
  }

  async function revokeWorker(worker: WorkerCredential) {
    setSaving(worker.id);
    setError("");
    try {
      const response = await fetch("/api/runtime/workers/" + worker.id, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ is_active: false }),
      });
      if (!response.ok) throw new Error(await errorMessage(response));
      const updated = (await response.json()) as WorkerCredential;
      setWorkers((current) => current.map((item) => item.id === updated.id ? updated : item));
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Worker credential could not be revoked.");
    } finally {
      setSaving("");
    }
  }

  async function copyWorkerToken() {
    try {
      await navigator.clipboard.writeText(newWorkerToken);
      setCopied(true);
    } catch {
      setError("Clipboard access was unavailable. Copy the one-time token manually.");
    }
  }

  return (
    <section className="runtime-operations">
      <div className="runtime-section-heading">
        <div>
          <span className="eyebrow">ORCHESTRATION CONTROL PLANE</span>
          <h2>Run operations</h2>
          <p>Route assigned work through policy, human approval and a bounded worker lease.</p>
        </div>
        <span className="status-badge status-warning">Restricted advisory worker</span>
      </div>

      <div className="governance-notice">
        <Icon name="shield-check" size={17} />
        <div>
          <strong>Advisory execution only — no tools or external actions enabled</strong>
          <span>Approved runs can be processed by the optional Ollama worker and returned as structured analysis with usage telemetry. Shell, browser, tool calling and external integration execution remain disabled.</span>
        </div>
      </div>
      {error ? <div className="inline-error" role="alert">{error}</div> : null}
      {canReadRuns ? <TokenBudgetManager canManage={canManageWorkers} /> : null}

      {canAssignTasks ? (
        <form className="runtime-form" onSubmit={assignTask}>
          <div className="module-form-heading">
            <div><span className="eyebrow">TASK ROUTING</span><h3>Assign work to a specialist</h3></div>
            <span className="form-side-note">Active agents only</span>
          </div>
          <div className="runtime-form-grid">
            <label><span>Unfinished task</span>
              <select value={assignTaskId} onChange={(event) => setAssignTaskId(event.target.value)}>
                <option value="">Select task</option>
                {assignableTasks.map((task) => <option key={task.id} value={task.id}>{task.title} — {niceStatus(task.status)}</option>)}
              </select>
            </label>
            <label><span>Specialist agent</span>
              <select value={assignAgentId} onChange={(event) => setAssignAgentId(event.target.value)}>
                <option value="">Select agent</option>
                {activeAgents.map((agent) => <option key={agent.id} value={agent.id}>{agent.name}</option>)}
              </select>
            </label>
            <button className="secondary-action" type="submit" disabled={saving === "assign" || !assignTaskId || !assignAgentId}>
              {saving === "assign" ? "Assigning…" : "Assign task"}
            </button>
          </div>
        </form>
      ) : null}

      {canRequestRuns ? (
        <form className="runtime-form" onSubmit={requestRun}>
          <div className="module-form-heading">
            <div><span className="eyebrow">RUN ADMISSION</span><h3>Request an approved agent run</h3></div>
            <span className="form-side-note">Human approval required</span>
          </div>
          <div className="runtime-form-grid">
            <label><span>Assigned task</span>
              <select value={runTaskId} onChange={(event) => {
                const nextId = event.target.value;
                setRunTaskId(nextId);
                const nextTask = tasks.find((task) => task.id === nextId);
                if (nextTask?.assigned_agent_id) setRunAgentId(nextTask.assigned_agent_id);
              }}>
                <option value="">Select assigned task</option>
                {runnableTasks.map((task) => <option key={task.id} value={task.id}>{task.title}</option>)}
              </select>
            </label>
            <label><span>Assigned specialist</span>
              <select value={runAgentId} onChange={(event) => setRunAgentId(event.target.value)}>
                <option value="">Select agent</option>
                {activeAgents.map((agent) => <option key={agent.id} value={agent.id}>{agent.name}</option>)}
              </select>
            </label>
            <label className="runtime-field-wide"><span>Instruction / run brief</span>
              <textarea value={instruction} onChange={(event) => setInstruction(event.target.value)} minLength={10} maxLength={8000} rows={3} placeholder="Specify intended advisory output, boundaries and acceptance criteria." required />
            </label>
            <button className="primary-action" type="submit" disabled={saving === "run" || !runTaskId || !runAgentId || instruction.trim().length < 10}>
              <Icon name="shield-check" size={15} /> {saving === "run" ? "Submitting…" : "Submit for approval"}
            </button>
          </div>
          <p className="form-footnote">Requires an enabled <code>agent.run.execute</code> policy. Submission creates an approval request; it does not start a worker.</p>
        </form>
      ) : null}

      <div className="runtime-list-heading">
        <div><span className="eyebrow">EXECUTION RECORDS</span><h3>Agent runs <span className="count-chip">{runs.length}</span></h3></div>
        <button className="quiet-action" type="button" onClick={() => void refresh()} disabled={loading}><Icon name="clock" size={14} /> Refresh</button>
      </div>
      {loading ? <div className="module-loading">Loading runtime records…</div> : null}
      {!loading && runs.length === 0 ? <div className="module-empty-state compact-empty"><Icon name="activity" size={22} /><strong>No agent runs recorded</strong><span>Runs appear after a task is assigned and submitted through an active workspace policy.</span></div> : null}
      {!canReadRuns ? <div className="form-footnote">Your role does not permit reading runtime records.</div> : null}
      <div className="runtime-run-list">
        {runs.map((run) => {
          const task = tasks.find((item) => item.id === run.task_id);
          const agent = agents.find((item) => item.id === run.agent_id);
          const usage = usageSummary(run.output_payload);
          return (
            <article className="runtime-run-card" key={run.id}>
              <div className="runtime-run-top">
                <span className={"state-pill state-" + run.status}>{niceStatus(run.status)}</span>
                <span className="runtime-run-id">{shortId(run.id)}</span>
                <span className="runtime-run-attempt">Attempt {run.attempt_count}/{run.max_attempts}</span>
              </div>
              <h4>{task?.title ?? "Task record"}</h4>
              <div className="runtime-run-agent">{agent?.name ?? "Agent"} · {run.approval_request_id ? "Approval " + shortId(run.approval_request_id) : "No approval linked"}</div>
              <div className="runtime-run-facts">
                <span>Created {new Date(run.created_at).toLocaleString()}</span>
                <span>Deadline {new Date(run.hard_deadline_at).toLocaleString()}</span>
                {run.worker_instance_id ? <span>Worker {run.worker_instance_id}</span> : null}
              </div>
              {usage ? <div className="runtime-usage-facts"><Icon name="activity" size={12} /> {usage}</div> : null}
              {run.last_error_message ? <div className="runtime-run-error">{run.last_error_code}: {run.last_error_message}</div> : null}
              {run.output_payload ? <details className="runtime-output"><summary>Recorded output</summary><pre>{JSON.stringify(run.output_payload, null, 2)}</pre></details> : null}
              <div className="runtime-run-actions">
                <button className="quiet-action" type="button" onClick={() => void loadEvents(run.id)} disabled={saving === "events:" + run.id}>View events</button>
                {canCancelRuns && !["succeeded", "failed", "cancelled"].includes(run.status) ? <button className="quiet-action quiet-danger" type="button" onClick={() => void cancelRun(run)} disabled={saving === run.id}>Cancel run</button> : null}
              </div>
              {events[run.id] ? (
                <div className="runtime-events">
                  {events[run.id].map((event) => (
                    <div className="runtime-event-row" key={event.id}>
                      <span>{event.event_type.replaceAll(".", " ")}</span>
                      <small>{new Date(event.created_at).toLocaleString()}</small>
                    </div>
                  ))}
                </div>
              ) : null}
            </article>
          );
        })}
      </div>

      {canManageWorkers ? (
        <div className="runtime-worker-section">
          <div className="runtime-list-heading">
            <div><span className="eyebrow">WORKER IDENTITY</span><h3>Worker credentials <span className="count-chip">{workers.length}</span></h3></div>
          </div>
          <div className="governance-notice">
            <Icon name="lock" size={17} />
            <div><strong>Credentials are scoped and revealed once</strong><span>Only the token hash is stored. Creating one does not deploy a worker or provide shell, model or tool permissions.</span></div>
          </div>
          <form className="runtime-form" onSubmit={createWorker}>
            <div className="runtime-form-grid">
              <label><span>Credential label</span><input value={workerName} onChange={(event) => setWorkerName(event.target.value)} minLength={3} maxLength={120} required /></label>
              <button className="secondary-action" type="submit" disabled={saving === "worker:new"}>{saving === "worker:new" ? "Creating…" : "Create worker credential"}</button>
            </div>
          </form>
          {newWorkerToken ? (
            <div className="worker-token-reveal">
              <strong>{newWorkerName} — token shown once</strong>
              <code>{newWorkerToken}</code>
              <button className="secondary-action" type="button" onClick={() => void copyWorkerToken()}>{copied ? "Copied" : "Copy token"}</button>
              <span>Store it in the isolated worker's secret manager. Do not paste it into prompts, tasks, source control or browser storage. This screen will not retrieve it again.</span>
              <button className="quiet-action" type="button" onClick={() => { setNewWorkerToken(""); setCopied(false); }}>Dismiss token</button>
            </div>
          ) : null}
          <div className="worker-credential-list">
            {workers.map((worker) => (
              <div className="worker-credential-row" key={worker.id}>
                <div><strong>{worker.name}</strong><small>{shortId(worker.id)} · Created {new Date(worker.created_at).toLocaleDateString()}</small></div>
                <span className={worker.is_active ? "state-pill state-active" : "state-pill state-retired"}>{worker.is_active ? "Active" : "Revoked"}</span>
                {worker.is_active ? <button className="quiet-action quiet-danger" type="button" onClick={() => void revokeWorker(worker)} disabled={saving === worker.id}>Revoke</button> : null}
              </div>
            ))}
          </div>
        </div>
      ) : null}
    </section>
  );
}
