"use client";

import { useCallback, useEffect, useState, type FormEvent } from "react";

import { Icon } from "@/components/icon";
import type { ActiveContext, Agent, AgentStatus } from "@/lib/types";

type ApiError = { detail?: string; message?: string };

async function errorMessage(response: Response): Promise<string> {
  try {
    const body = (await response.json()) as ApiError;
    return body.detail ?? body.message ?? `Request failed (${response.status}).`;
  } catch {
    return `Request failed (${response.status}).`;
  }
}

export function AgentRegistry() {
  const [agents, setAgents] = useState<Agent[]>([]);
  const [canManage, setCanManage] = useState(false);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState("");
  const [error, setError] = useState("");
  const [agentKey, setAgentKey] = useState("");
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [capabilities, setCapabilities] = useState("research, synthesis");
  const [requestedTools, setRequestedTools] = useState("");

  const loadAgents = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const response = await fetch("/api/agents", { cache: "no-store" });
      if (!response.ok) throw new Error(await errorMessage(response));
      setAgents((await response.json()) as Agent[]);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Agent registry could not be loaded.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadAgents();
    void (async () => {
      try {
        const response = await fetch("/api/context", { cache: "no-store" });
        if (!response.ok) return;
        const body = (await response.json()) as { context: ActiveContext | null };
        setCanManage(body.context?.permissions.includes("agent.manage") ?? false);
      } catch {
        setCanManage(false);
      }
    })();
  }, [loadAgents]);

  async function registerAgent(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSaving("new");
    setError("");
    try {
      const response = await fetch("/api/agents", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          agent_key: agentKey.trim(),
          name: name.trim(),
          description: description.trim() || null,
          capabilities: capabilities.split(",").map((item) => item.trim()).filter(Boolean),
          requested_tools: requestedTools.split(",").map((item) => item.trim()).filter(Boolean),
        }),
      });
      if (!response.ok) throw new Error(await errorMessage(response));
      const created = (await response.json()) as Agent;
      setAgents((current) => [...current, created].sort((a, b) => a.name.localeCompare(b.name)));
      setAgentKey("");
      setName("");
      setDescription("");
      setCapabilities("research, synthesis");
      setRequestedTools("");
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Agent could not be registered.");
    } finally {
      setSaving("");
    }
  }

  async function updateAgent(agent: Agent, status: AgentStatus) {
    setSaving(agent.id);
    setError("");
    try {
      const response = await fetch(`/api/agents/${agent.id}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ status }),
      });
      if (!response.ok) throw new Error(await errorMessage(response));
      const updated = (await response.json()) as Agent;
      setAgents((current) => current.map((item) => item.id === updated.id ? updated : item));
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Agent could not be updated.");
    } finally {
      setSaving("");
    }
  }

  return (
    <div className="workspace-module">
      <div className="governance-notice">
        <Icon name="lock" size={17} />
        <div><strong>Advisory registry only</strong><span>Registration and activation do not start a worker, grant tools or authorise external actions. Requested tools remain metadata until separately approved by a future execution-control layer.</span></div>
      </div>

      {canManage ? <form className="module-create-form" onSubmit={registerAgent}>
        <div className="module-form-heading"><div><span className="eyebrow">AGENT REGISTRATION</span><h2>Register a specialist</h2></div><span className="form-side-note">No execution privileges</span></div>
        <div className="form-fields agent-form-grid">
          <label><span>Agent key</span><input value={agentKey} onChange={(event) => setAgentKey(event.target.value.toLowerCase().replace(/\s+/g, "-"))} placeholder="research-analyst" pattern="^[a-z][a-z0-9\-]*$" minLength={3} maxLength={80} required /></label>
          <label><span>Display name</span><input value={name} onChange={(event) => setName(event.target.value)} placeholder="Research Analyst" minLength={2} maxLength={160} required /></label>
          <label className="agent-field-wide"><span>Description</span><input value={description} onChange={(event) => setDescription(event.target.value)} placeholder="Mandate and intended use" maxLength={10000} /></label>
          <label className="agent-field-wide"><span>Capabilities <small>Comma-separated</small></span><input value={capabilities} onChange={(event) => setCapabilities(event.target.value)} placeholder="research, synthesis" required /></label>
          <label className="agent-field-wide"><span>Requested tools <small>Recorded as requests only</small></span><input value={requestedTools} onChange={(event) => setRequestedTools(event.target.value)} placeholder="github.read, web.search" /></label>
          <div className="agent-submit"><button className="primary-action" type="submit" disabled={saving === "new"}><Icon name="plus" size={15} /> {saving === "new" ? "Registering…" : "Register agent"}</button></div>
        </div>
      </form> : <div className="governance-notice"><Icon name="lock" size={17} /><div><strong>Registry administration restricted</strong><span>Your workspace role can review agent records but cannot register or change them.</span></div></div>}

      {error ? <div className="inline-error" role="alert">{error}</div> : null}
      <div className="module-list-heading">
        <div><span className="eyebrow">WORKSPACE DIRECTORY</span><h2>Registered agents <span className="count-chip">{agents.length}</span></h2></div>
        <button className="quiet-action" type="button" onClick={() => void loadAgents()} disabled={loading}><Icon name="clock" size={14} /> Refresh</button>
      </div>
      {loading ? <div className="module-loading">Loading agent registry…</div> : null}
      {!loading && agents.length === 0 ? <div className="module-empty-state"><Icon name="bot" size={25} /><strong>No agents registered</strong><span>Register a specialist to catalogue its mandate and declared capabilities.</span></div> : null}
      <div className="agent-grid">
        {agents.map((agent) => (
          <article className="agent-card" key={agent.id}>
            <div className="agent-card-top"><div className="agent-avatar"><Icon name="bot" size={20} /></div><span className={`state-pill state-${agent.status}`}>{agent.status}</span></div>
            <h3>{agent.name}</h3>
            <span className="agent-key">{agent.agent_key} · v{agent.version}</span>
            {agent.description ? <p>{agent.description}</p> : null}
            <div className="agent-capabilities">{agent.capabilities.map((capability) => <span key={capability}>{capability}</span>)}</div>
            <div className="agent-security-line"><Icon name="lock" size={13} /><span>Advisory mode · {agent.tool_grants.length} tool grants</span></div>
            {agent.requested_tools.length ? <div className="agent-requested-tools">Requested: {agent.requested_tools.join(", ")}</div> : null}
            <div className="agent-card-actions">
              {canManage && (agent.status === "draft" || agent.status === "paused") ? <button className="quiet-action" type="button" onClick={() => void updateAgent(agent, "active")} disabled={saving === agent.id}>Activate registry</button> : null}
              {canManage && agent.status === "active" ? <button className="quiet-action" type="button" onClick={() => void updateAgent(agent, "paused")} disabled={saving === agent.id}>Pause</button> : null}
              {canManage && agent.status !== "retired" ? <button className="quiet-action quiet-danger" type="button" onClick={() => void updateAgent(agent, "retired")} disabled={saving === agent.id}>Retire</button> : null}
            </div>
          </article>
        ))}
      </div>
    </div>
  );
}
