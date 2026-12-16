"use client";

import { useCallback, useEffect, useState } from "react";

import { Icon } from "@/components/icon";
import type { AuditEvent } from "@/lib/types";

type ApiError = { detail?: string; message?: string };

function shortId(value: string): string {
  return value.length > 12 ? `${value.slice(0, 8)}…${value.slice(-4)}` : value;
}

async function errorMessage(response: Response): Promise<string> {
  try {
    const body = (await response.json()) as ApiError;
    return body.detail ?? body.message ?? `Request failed (${response.status}).`;
  } catch {
    return `Request failed (${response.status}).`;
  }
}

export function AuditFeed() {
  const [events, setEvents] = useState<AuditEvent[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const refresh = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const response = await fetch("/api/audit?limit=100", { cache: "no-store" });
      if (!response.ok) throw new Error(await errorMessage(response));
      setEvents((await response.json()) as AuditEvent[]);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Audit events could not be loaded.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { void refresh(); }, [refresh]);

  return (
    <div className="workspace-module">
      <div className="governance-notice">
        <Icon name="database" size={17} />
        <div><strong>Workspace audit stream</strong><span>Events are written with the underlying business transaction and are read within the active tenant scope. Runtime users cannot update or delete audit records.</span></div>
      </div>
      {error ? <div className="inline-error" role="alert">{error}</div> : null}
      <div className="module-list-heading">
        <div><span className="eyebrow">EVENT PROVENANCE</span><h2>Recent events <span className="count-chip">{events.length}</span></h2></div>
        <button className="quiet-action" type="button" onClick={() => void refresh()} disabled={loading}><Icon name="clock" size={14} /> Refresh</button>
      </div>
      {loading ? <div className="module-loading">Reading audit stream…</div> : null}
      {!loading && events.length === 0 ? <div className="module-empty-state"><Icon name="activity" size={25} /><strong>No audit events recorded</strong><span>Workspace changes, approval decisions and governance events will appear when they occur.</span></div> : null}
      <div className="audit-list">
        {events.map((event) => (
          <article className="audit-row" key={event.id}>
            <div className="audit-mark"><Icon name="activity" size={15} /></div>
            <div className="audit-event-copy">
              <strong>{event.event_type.replaceAll(".", " ")}</strong>
              <span>{event.resource_type} · {shortId(event.resource_id)}</span>
              <small>{event.actor_display_name ?? "Unknown actor"} · {shortId(event.actor_user_id)}</small>
            </div>
            <div className="audit-event-time">{new Date(event.created_at).toLocaleString()}</div>
            <details className="audit-metadata"><summary>Details</summary><pre>{JSON.stringify({
              correlation_id: event.correlation_id,
              actor_user_id: event.actor_user_id,
              resource_id: event.resource_id,
              ...event.metadata,
            }, null, 2)}</pre></details>
          </article>
        ))}
      </div>
    </div>
  );
}
