"use client";

import { useCallback, useEffect, useState, type FormEvent } from "react";

import { Icon } from "@/components/icon";
import type { ActiveContext, IntegrationRecord, IntegrationStatus } from "@/lib/types";

type ApiError = { detail?: string; message?: string };

const categories = [
  { value: "engineering", label: "Engineering execution" },
  { value: "family_office", label: "Family office operations" },
  { value: "source_control", label: "Source control" },
  { value: "model_provider", label: "Model provider" },
  { value: "other", label: "Other approved system" },
] as const;

async function errorMessage(response: Response): Promise<string> {
  try {
    const body = (await response.json()) as ApiError;
    return body.detail ?? body.message ?? `Request failed (${response.status}).`;
  } catch {
    return `Request failed (${response.status}).`;
  }
}

function categoryLabel(value: string): string {
  return categories.find((item) => item.value === value)?.label ?? value.replaceAll("_", " ");
}

export function IntegrationRegistry() {
  const [integrations, setIntegrations] = useState<IntegrationRecord[]>([]);
  const [canManage, setCanManage] = useState(false);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState("");
  const [error, setError] = useState("");
  const [name, setName] = useState("");
  const [providerKey, setProviderKey] = useState("");
  const [category, setCategory] = useState("other");
  const [serviceIdentity, setServiceIdentity] = useState("");
  const [secretReference, setSecretReference] = useState("");
  const [notes, setNotes] = useState("");

  const refresh = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const [contextResponse, integrationsResponse] = await Promise.all([
        fetch("/api/context", { cache: "no-store" }),
        fetch("/api/integrations", { cache: "no-store" }),
      ]);
      if (!contextResponse.ok) throw new Error(await errorMessage(contextResponse));
      if (!integrationsResponse.ok) throw new Error(await errorMessage(integrationsResponse));
      const contextBody = (await contextResponse.json()) as { context: ActiveContext | null };
      setCanManage(contextBody.context?.permissions.includes("integration.manage") ?? false);
      setIntegrations((await integrationsResponse.json()) as IntegrationRecord[]);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Integration registry could not be loaded.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { void refresh(); }, [refresh]);

  async function createIntegration(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSaving("new");
    setError("");
    try {
      const response = await fetch("/api/integrations", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          name: name.trim(),
          provider_key: providerKey.trim(),
          category,
          service_identity: serviceIdentity.trim() || null,
          secret_reference: secretReference.trim() || null,
          notes: notes.trim(),
        }),
      });
      if (!response.ok) throw new Error(await errorMessage(response));
      const created = (await response.json()) as IntegrationRecord;
      setIntegrations((current) => [...current, created].sort((a, b) => a.name.localeCompare(b.name)));
      setName("");
      setProviderKey("");
      setCategory("other");
      setServiceIdentity("");
      setSecretReference("");
      setNotes("");
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Integration could not be registered.");
    } finally {
      setSaving("");
    }
  }

  async function updateStatus(item: IntegrationRecord, status: IntegrationStatus) {
    setSaving(item.id);
    setError("");
    try {
      const response = await fetch(`/api/integrations/${item.id}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ status }),
      });
      if (!response.ok) throw new Error(await errorMessage(response));
      const updated = (await response.json()) as IntegrationRecord;
      setIntegrations((current) => current.map((entry) => entry.id === updated.id ? updated : entry));
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Integration could not be updated.");
    } finally {
      setSaving("");
    }
  }

  return (
    <div className="workspace-module">
      <div className="governance-notice">
        <Icon name="lock" size={17} />
        <div>
          <strong>Registry metadata only</strong>
          <span>PENTAGON stores the approved boundary, scoped service identity and secret-manager reference. Separate read-only provider clients may retrieve allowlisted evidence only after the boundary is active; the registry never stores credential material or performs outbound calls itself.</span>
        </div>
      </div>

      {canManage ? <form className="module-create-form" onSubmit={createIntegration}>
        <div className="module-form-heading">
          <div><span className="eyebrow">CONNECTION REGISTRATION</span><h2>Register an integration boundary</h2></div>
          <span className="form-side-note">Reference only · no secret material</span>
        </div>
        <div className="form-fields agent-form-grid">
          <label><span>Display name</span><input value={name} onChange={(event) => setName(event.target.value)} placeholder="GitHub read-only" minLength={2} maxLength={160} required /></label>
          <label><span>Provider key</span><input value={providerKey} onChange={(event) => setProviderKey(event.target.value.toLowerCase().replace(/\s+/g, "-"))} placeholder="github-readonly" pattern="^[a-z][a-z0-9-]*$" minLength={3} maxLength={80} required /></label>
          <label><span>Category</span><select value={category} onChange={(event) => setCategory(event.target.value)}>{categories.map((item) => <option key={item.value} value={item.value}>{item.label}</option>)}</select></label>
          <label><span>Scoped service identity <small>Required before activation</small></span><input value={serviceIdentity} onChange={(event) => setServiceIdentity(event.target.value)} placeholder="svc:pentagon-github-readonly" maxLength={160} /></label>
          <label className="agent-field-wide"><span>Secret reference <small>URI only, never the secret</small></span><input value={secretReference} onChange={(event) => setSecretReference(event.target.value)} placeholder="vault://integrations/github-readonly" maxLength={240} /></label>
          <label className="agent-field-wide"><span>Boundary notes</span><input value={notes} onChange={(event) => setNotes(event.target.value)} placeholder="Approved data boundary, owner and purpose" maxLength={2000} /></label>
          <div className="agent-submit"><button className="primary-action" type="submit" disabled={saving === "new"}><Icon name="plus" size={15} /> {saving === "new" ? "Registering…" : "Register integration"}</button></div>
        </div>
      </form> : <div className="governance-notice"><Icon name="lock" size={17} /><div><strong>Registry administration restricted</strong><span>Your workspace role can review integration records but cannot register or change them.</span></div></div>}

      {error ? <div className="inline-error" role="alert">{error}</div> : null}
      <div className="module-list-heading">
        <div><span className="eyebrow">WORKSPACE REGISTRY</span><h2>Approved boundaries <span className="count-chip">{integrations.length}</span></h2></div>
        <button className="quiet-action" type="button" onClick={() => void refresh()} disabled={loading}><Icon name="clock" size={14} /> Refresh</button>
      </div>
      {loading ? <div className="module-loading">Loading integration registry…</div> : null}
      {!loading && integrations.length === 0 ? <div className="module-empty-state"><Icon name="plug" size={25} /><strong>No integrations registered</strong><span>Register an approved system boundary, service identity and secret reference before connecting it.</span></div> : null}
      <div className="agent-grid">
        {integrations.map((item) => (
          <article className="agent-card" key={item.id}>
            <div className="agent-card-top"><div className="agent-avatar"><Icon name="plug" size={20} /></div><span className={`state-pill state-${item.status}`}>{item.status}</span></div>
            <h3>{item.name}</h3>
            <span className="agent-key">{item.provider_key} · {categoryLabel(item.category)}</span>
            {item.notes ? <p>{item.notes}</p> : null}
            <div className="agent-requested-tools">Service identity: {item.service_identity ?? "Not assigned"}</div>
            <div className="agent-requested-tools">Secret reference: {item.secret_reference ?? "Not linked"}</div>
            <div className="agent-security-line"><Icon name="lock" size={13} /><span>No outbound connection is opened by this registry</span></div>
            <div className="agent-card-actions">
              {canManage && item.status !== "active" ? <button className="quiet-action" type="button" onClick={() => void updateStatus(item, "active")} disabled={saving === item.id}>Activate boundary</button> : null}
              {canManage && item.status === "active" ? <button className="quiet-action quiet-danger" type="button" onClick={() => void updateStatus(item, "disabled")} disabled={saving === item.id}>Disable</button> : null}
            </div>
          </article>
        ))}
      </div>
    </div>
  );
}
