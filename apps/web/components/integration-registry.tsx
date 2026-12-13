"use client";

import { useCallback, useEffect, useState } from "react";

import { Icon } from "@/components/icon";
import type { ActiveContext } from "@/lib/types";

interface IntegrationCatalogEntry {
  system_key: string;
  display_name: string;
  summary: string;
  data_classification: string;
  target_access_mode: "read_only";
  readiness_state: string;
  readiness_note: string;
  registered: boolean;
  registration_status: string | null;
  registered_at: string | null;
}

type ApiError = { detail?: string; message?: string };

async function errorMessage(response: Response): Promise<string> {
  try {
    const body = (await response.json()) as ApiError;
    return body.detail ?? body.message ?? "Request failed (" + response.status + ").";
  } catch {
    return "Request failed (" + response.status + ").";
  }
}

function readinessLabel(value: string): string {
  return value.split("_").join(" ");
}

export function IntegrationRegistry() {
  const [items, setItems] = useState<IntegrationCatalogEntry[]>([]);
  const [canManage, setCanManage] = useState(false);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState("");
  const [error, setError] = useState("");

  const refresh = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const [registryResponse, contextResponse] = await Promise.all([
        fetch("/api/integrations", { cache: "no-store" }),
        fetch("/api/context", { cache: "no-store" }),
      ]);
      if (!registryResponse.ok) throw new Error(await errorMessage(registryResponse));
      setItems((await registryResponse.json()) as IntegrationCatalogEntry[]);
      if (contextResponse.ok) {
        const body = (await contextResponse.json()) as { context: ActiveContext | null };
        setCanManage(body.context?.permissions.includes("integration.manage") ?? false);
      } else {
        setCanManage(false);
      }
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Integration registry could not be loaded.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { void refresh(); }, [refresh]);

  async function register(systemKey: string) {
    setSaving(systemKey);
    setError("");
    try {
      const response = await fetch("/api/integrations", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ system_key: systemKey }),
      });
      if (!response.ok) throw new Error(await errorMessage(response));
      const created = (await response.json()) as { created_at: string; status: string };
      setItems((current) => current.map((item) => item.system_key === systemKey
        ? { ...item, registered: true, registration_status: created.status, registered_at: created.created_at }
        : item));
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "The integration could not be added to the plan.");
    } finally {
      setSaving("");
    }
  }

  return (
    <div className="workspace-module">
      <div className="governance-notice">
        <Icon name="lock" size={17} />
        <div>
          <strong>Planning registry only — no live connections</strong>
          <span>Adding a system records an integration plan. It does not connect to that system, retrieve data, store credentials, call a model or grant permission to execute external actions.</span>
        </div>
      </div>

      {error ? <div className="inline-error" role="alert">{error}</div> : null}

      <div className="module-list-heading">
        <div>
          <span className="eyebrow">ROY AI GROUP SYSTEMS</span>
          <h2>Integration roadmap <span className="count-chip">{items.length}</span></h2>
        </div>
        <button className="quiet-action" type="button" onClick={() => void refresh()} disabled={loading}>
          <Icon name="clock" size={14} /> Refresh
        </button>
      </div>

      {loading ? <div className="module-loading">Loading integration roadmap…</div> : null}
      {!loading && items.length === 0 ? (
        <div className="module-empty-state">
          <Icon name="plug" size={25} />
          <strong>Integration catalogue unavailable</strong>
          <span>Workspace access or the integration registry could not be verified.</span>
        </div>
      ) : null}

      <div className="agent-grid">
        {items.map((item) => (
          <article className="agent-card" key={item.system_key}>
            <div className="agent-card-top">
              <div className="agent-avatar"><Icon name="plug" size={20} /></div>
              <span className={"state-pill " + (item.registered ? "state-planned" : item.readiness_state === "not_started" ? "" : "state-blocked")}>
                {item.registered ? "planned" : readinessLabel(item.readiness_state)}
              </span>
            </div>
            <h3>{item.display_name}</h3>
            <p>{item.summary}</p>
            <div className="agent-capabilities">
              <span>{readinessLabel(item.data_classification)}</span>
              <span>{readinessLabel(item.target_access_mode)}</span>
            </div>
            <div className="agent-security-line">
              <Icon name="shield-check" size={13} />
              <span>{item.registered ? "Recorded in this workspace" : "Not registered"}</span>
            </div>
            <div className="agent-requested-tools">{item.readiness_note}</div>
            {canManage && !item.registered ? (
              <div className="agent-card-actions">
                <button
                  className="quiet-action"
                  type="button"
                  onClick={() => void register(item.system_key)}
                  disabled={saving === item.system_key}
                >
                  <Icon name="plus" size={14} />
                  {saving === item.system_key ? "Adding…" : "Add to integration plan"}
                </button>
              </div>
            ) : null}
          </article>
        ))}
      </div>
    </div>
  );
}
