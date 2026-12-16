"use client";

import { useCallback, useEffect, useState } from "react";

type AuthSession = {
  id: string;
  created_at: string;
  expires_at: string;
  user_agent: string | null;
  is_current: boolean;
};

function describeUserAgent(value: string | null): string {
  if (!value) return "Unidentified browser or device";
  let browser = "Browser";
  if (/Edg\//.test(value)) browser = "Edge";
  else if (/Firefox\//.test(value)) browser = "Firefox";
  else if (/Chrome\//.test(value)) browser = "Chrome";
  else if (/Safari\//.test(value)) browser = "Safari";
  let platform = "Unknown platform";
  if (/iPhone|iPad|iPod/.test(value)) platform = "iOS";
  else if (/Android/.test(value)) platform = "Android";
  else if (/Mac OS X|Macintosh/.test(value)) platform = "macOS";
  else if (/Windows/.test(value)) platform = "Windows";
  else if (/Linux/.test(value)) platform = "Linux";
  return `${browser} on ${platform}`;
}

async function api<T>(path: string, method = "GET"): Promise<T> {
  const response = await fetch(path, { method, cache: "no-store" });
  const payload = (await response.json().catch(() => ({}))) as {
    detail?: string;
    message?: string;
  };
  if (!response.ok) {
    throw new Error(payload.detail ?? payload.message ?? "The session request failed.");
  }
  return payload as T;
}

export function SessionManager() {
  const [sessions, setSessions] = useState<AuthSession[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");

  const load = useCallback(async () => {
    try {
      setSessions(await api<AuthSession[]>("/api/auth/sessions"));
      setError("");
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Unable to load active sessions.");
    }
  }, []);

  useEffect(() => { void load(); }, [load]);

  async function revoke(item: AuthSession) {
    if (item.is_current) return;
    if (!window.confirm("Revoke this device session? It will need to sign in again.")) return;
    setBusy(true);
    setError("");
    setMessage("");
    try {
      await api(`/api/auth/sessions/${encodeURIComponent(item.id)}`, "DELETE");
      setMessage("Session revoked. The device will need to sign in again.");
      await load();
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "The session could not be revoked.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="surface-card settings-section">
      <div className="surface-card-heading">
        <div><span className="eyebrow">DEVICE GOVERNANCE</span><h2>Active sessions</h2></div>
        <span className="status-badge status-success">{sessions.length} active</span>
      </div>
      <p className="passkey-intro">
        Review account sessions and revoke access on devices you no longer use. Revoking another session
        requires recent step-up verification.
      </p>
      {error && <p className="passkey-error" role="alert">{error}</p>}
      {message && <p className="passkey-message" role="status">{message}</p>}
      <div className="passkey-list">
        {sessions.length === 0 ? (
          <div className="passkey-empty">No active sessions were returned.</div>
        ) : sessions.map((item) => (
          <div className="passkey-row" key={item.id}>
            <div className="passkey-symbol">⌁</div>
            <div className="passkey-details">
              <strong>{describeUserAgent(item.user_agent)}</strong>
              <span>{item.is_current ? "This session" : "Other active session"}</span>
              <small>Created {new Date(item.created_at).toLocaleString()} · Expires {new Date(item.expires_at).toLocaleString()}</small>
            </div>
            <button
              type="button"
              className="secondary-action"
              onClick={() => void revoke(item)}
              disabled={busy || item.is_current}
            >
              {item.is_current ? "Current" : "Revoke"}
            </button>
          </div>
        ))}
      </div>
      <div className="passkey-actions">
        <button type="button" className="secondary-action" onClick={() => void load()} disabled={busy}>
          Refresh sessions
        </button>
      </div>
    </section>
  );
}
