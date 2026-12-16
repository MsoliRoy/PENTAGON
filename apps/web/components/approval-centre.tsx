"use client";

import { useCallback, useEffect, useState, type FormEvent } from "react";

import { Icon } from "@/components/icon";
import type { ActiveContext, ApprovalRequest, PolicyRule } from "@/lib/types";

type ApiError = { detail?: string; message?: string };

async function errorMessage(response: Response): Promise<string> {
  try {
    const body = (await response.json()) as ApiError;
    return body.detail ?? body.message ?? `Request failed (${response.status}).`;
  } catch {
    return `Request failed (${response.status}).`;
  }
}

export function ApprovalCentre() {
  const [approvals, setApprovals] = useState<ApprovalRequest[]>([]);
  const [rules, setRules] = useState<PolicyRule[]>([]);
  const [context, setContext] = useState<ActiveContext | null>(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState("");
  const [error, setError] = useState("");
  const [actionKey, setActionKey] = useState("");
  const [riskLevel, setRiskLevel] = useState<"low" | "medium" | "high" | "critical">("medium");
  const [requiredApprovals, setRequiredApprovals] = useState("1");
  const [requestActionKey, setRequestActionKey] = useState("");
  const [resourceType, setResourceType] = useState("operation");
  const [requestTitle, setRequestTitle] = useState("");
  const [requestReason, setRequestReason] = useState("");
  const [requestPayload, setRequestPayload] = useState("{}");

  const refresh = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const [approvalResponse, ruleResponse, contextResponse] = await Promise.all([
        fetch("/api/approvals", { cache: "no-store" }),
        fetch("/api/policy/rules", { cache: "no-store" }),
        fetch("/api/context", { cache: "no-store" }),
      ]);
      if (!approvalResponse.ok) throw new Error(await errorMessage(approvalResponse));
      setApprovals((await approvalResponse.json()) as ApprovalRequest[]);
      if (ruleResponse.ok) setRules((await ruleResponse.json()) as PolicyRule[]);
      if (contextResponse.ok) {
        const body = (await contextResponse.json()) as { context: ActiveContext | null };
        setContext(body.context);
      }
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Approval centre could not be loaded.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { void refresh(); }, [refresh]);

  const canManagePolicy = context?.permissions.includes("policy.manage") ?? false;
  const canDecide = context?.permissions.includes("approval.decide") ?? false;
  const canRequest = context?.permissions.includes("approval.request") ?? false;

  async function createRule(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSaving("rule");
    setError("");
    const required = riskLevel === "high" || riskLevel === "critical" ? Math.max(2, Number(requiredApprovals)) : Number(requiredApprovals);
    try {
      const response = await fetch("/api/policy/rules", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          action_key: actionKey.trim(),
          effect: "require_approval",
          risk_level: riskLevel,
          required_approvals: required,
          approver_roles: ["owner", "admin"],
          allow_requester_approval: false,
          approval_ttl_minutes: 60,
        }),
      });
      if (!response.ok) throw new Error(await errorMessage(response));
      setActionKey("");
      setRequiredApprovals("1");
      await refresh();
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Policy rule could not be created.");
    } finally {
      setSaving("");
    }
  }

  async function submitRequest(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSaving("request");
    setError("");
    let parsedPayload: Record<string, unknown>;
    try {
      const parsed: unknown = JSON.parse(requestPayload);
      if (parsed === null || typeof parsed !== "object" || Array.isArray(parsed)) {
        throw new Error("The action payload must be a JSON object.");
      }
      parsedPayload = parsed as Record<string, unknown>;
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Provide a valid JSON object.");
      setSaving("");
      return;
    }
    try {
      const response = await fetch("/api/approvals", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          action_key: requestActionKey.trim(),
          resource_type: resourceType.trim(),
          title: requestTitle.trim(),
          reason: requestReason.trim(),
          payload: parsedPayload,
        }),
      });
      if (!response.ok) throw new Error(await errorMessage(response));
      setRequestActionKey("");
      setResourceType("operation");
      setRequestTitle("");
      setRequestReason("");
      setRequestPayload("{}");
      await refresh();
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Approval request could not be submitted.");
    } finally {
      setSaving("");
    }
  }

  async function cancelRequest(approval: ApprovalRequest) {
    setSaving(approval.id);
    setError("");
    try {
      const response = await fetch(`/api/approvals/${approval.id}/cancel`, { method: "POST" });
      if (!response.ok) throw new Error(await errorMessage(response));
      const updated = (await response.json()) as ApprovalRequest;
      setApprovals((current) => current.map((item) => item.id === updated.id ? updated : item));
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Approval request could not be cancelled.");
    } finally {
      setSaving("");
    }
  }

  async function decide(approval: ApprovalRequest, decision: "approved" | "rejected") {
    setSaving(approval.id);
    setError("");
    try {
      const response = await fetch(`/api/approvals/${approval.id}/decisions`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ decision }),
      });
      if (!response.ok) throw new Error(await errorMessage(response));
      const updated = (await response.json()) as ApprovalRequest;
      setApprovals((current) => current.map((item) => item.id === updated.id ? updated : item));
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Decision could not be recorded.");
    } finally {
      setSaving("");
    }
  }

  return (
    <div className="workspace-module">
      <div className="governance-notice">
        <Icon name="shield-check" size={17} />
        <div><strong>Approval records do not execute actions</strong><span>Approval records preserve the reviewed action payload and required authority. A separate execution service must re-check policy, approval status and expiry before any external side effect.</span></div>
      </div>

      {canRequest ? (
        <form className="module-create-form" onSubmit={submitRequest}>
          <div className="module-form-heading"><div><span className="eyebrow">GOVERNED ACTION REQUEST</span><h2>Submit for authorisation</h2></div><span className="form-side-note">Policy required</span></div>
          <div className="form-fields request-form-grid">
            <label><span>Action key</span><input value={requestActionKey} onChange={(event) => setRequestActionKey(event.target.value.toLowerCase().replace(/\s+/g, "."))} placeholder="external.message.send" pattern="^[a-z][a-z0-9_.\-]*$" minLength={3} maxLength={120} required /></label>
            <label><span>Resource type</span><input value={resourceType} onChange={(event) => setResourceType(event.target.value)} minLength={2} maxLength={80} required /></label>
            <label className="request-field-wide"><span>Request title</span><input value={requestTitle} onChange={(event) => setRequestTitle(event.target.value)} placeholder="Describe the proposed operation" minLength={3} maxLength={240} required /></label>
            <label className="request-field-wide"><span>Reason for the action</span><textarea value={requestReason} onChange={(event) => setRequestReason(event.target.value)} placeholder="Explain the business purpose and expected outcome" minLength={10} maxLength={4000} required /></label>
            <label className="request-field-wide"><span>Action payload <small>JSON metadata only</small></span><textarea className="payload-editor" value={requestPayload} onChange={(event) => setRequestPayload(event.target.value)} spellCheck={false} rows={4} required /></label>
            <div className="agent-submit"><button className="primary-action" type="submit" disabled={saving === "request" || requestActionKey.trim().length < 3 || requestTitle.trim().length < 3 || requestReason.trim().length < 10}><Icon name="shield-check" size={15} /> {saving === "request" ? "Submitting…" : "Submit for approval"}</button></div>
          </div>
          <p className="form-footnote">A matching enabled workspace policy is mandatory. Do not include passwords, API keys, tokens, credentials or other secrets in the payload.</p>
        </form>
      ) : null}

      {canManagePolicy ? (
        <form className="module-create-form" onSubmit={createRule}>
          <div className="module-form-heading"><div><span className="eyebrow">POLICY ADMINISTRATION</span><h2>Define an approval threshold</h2></div><span className="form-side-note">Owner authority</span></div>
          <div className="form-fields policy-form-grid">
            <label><span>Action key</span><input value={actionKey} onChange={(event) => setActionKey(event.target.value.toLowerCase().replace(/\s+/g, "."))} placeholder="external.message.send" pattern="^[a-z][a-z0-9_.\-]*$" minLength={3} maxLength={120} required /></label>
            <label><span>Risk level</span><select value={riskLevel} onChange={(event) => {
              const next = event.target.value as typeof riskLevel;
              setRiskLevel(next);
              if (next === "high" || next === "critical") setRequiredApprovals("2");
            }}><option value="low">Low</option><option value="medium">Medium</option><option value="high">High</option><option value="critical">Critical</option></select></label>
            <label><span>Distinct approvals</span><select value={requiredApprovals} onChange={(event) => setRequiredApprovals(event.target.value)}><option value="1">1 approver</option><option value="2">2 approvers</option><option value="3">3 approvers</option></select></label>
            <button className="primary-action" type="submit" disabled={saving === "rule" || actionKey.trim().length < 3}><Icon name="plus" size={15} /> {saving === "rule" ? "Saving…" : "Create rule"}</button>
          </div>
          <p className="form-footnote">Approver roles are owner/admin. High and critical actions enforce a minimum of two approvals. Missing policy rules deny the request.</p>
        </form>
      ) : null}

      {error ? <div className="inline-error" role="alert">{error}</div> : null}
      <div className="module-list-heading">
        <div><span className="eyebrow">HUMAN AUTHORITY</span><h2>Approval queue <span className="count-chip">{approvals.filter((item) => item.status === "pending").length} pending</span></h2></div>
        <button className="quiet-action" type="button" onClick={() => void refresh()} disabled={loading}><Icon name="clock" size={14} /> Refresh</button>
      </div>
      {loading ? <div className="module-loading">Loading approval records…</div> : null}
      {!loading && approvals.length === 0 ? <div className="module-empty-state"><Icon name="shield-check" size={25} /><strong>No approval requests</strong><span>Requests created by policy-governed workflows will appear here. No action is treated as authorised in the absence of an approval record.</span></div> : null}
      <div className="approval-list">
        {approvals.map((approval) => {
          const selfApprovalAllowed = approval.requested_by === context?.user_id && approval.allow_requester_approval_snapshot;
          const canTakeDecision = canDecide && (approval.requested_by !== context?.user_id || selfApprovalAllowed);
          const elevatedRole = context?.organisation_role === "owner" || context?.organisation_role === "admin" || context?.workspace_role === "owner" || context?.workspace_role === "admin";
          const canCancel = (context?.permissions.includes("approval.cancel") ?? false) && (approval.requested_by === context?.user_id || elevatedRole);
          const approvedCount = approval.decisions.filter((item) => item.decision === "approved").length;
          return (
            <article className="approval-card" key={approval.id}>
              <div className="approval-card-top"><span className={`state-pill state-${approval.status}`}>{approval.status}</span><span className={`risk-pill risk-${approval.risk_level}`}>{approval.risk_level} risk</span></div>
              <h3>{approval.title}</h3>
              <div className="approval-action-key">{approval.action_key} · {approval.resource_type}</div>
              <p>{approval.reason}</p>
              <div className="approval-metadata"><span>{approvedCount}/{approval.required_approvals} approvals</span><span>Expires {new Date(approval.expires_at).toLocaleString()}</span></div>
              <div className="approval-payload-hash">Payload SHA-256 <code>{approval.payload_hash}</code></div>
              {approval.decisions.length ? <div className="decision-list">{approval.decisions.map((item) => <div className="decision-line" key={item.id}><span className={`decision-dot decision-${item.decision}`} />{item.decision} · {new Date(item.created_at).toLocaleString()}{item.comment ? <em>“{item.comment}”</em> : null}</div>)}</div> : null}
              {approval.status === "pending" && (canTakeDecision || canCancel) ? (
                <div className="approval-actions">
                  {canTakeDecision ? <button className="secondary-action" type="button" onClick={() => void decide(approval, "approved")} disabled={saving === approval.id}>Approve</button> : null}
                  {canTakeDecision ? <button className="quiet-action quiet-danger" type="button" onClick={() => void decide(approval, "rejected")} disabled={saving === approval.id}>Reject</button> : null}
                  {canCancel ? <button className="quiet-action" type="button" onClick={() => void cancelRequest(approval)} disabled={saving === approval.id}>Cancel request</button> : null}
                </div>
              ) : null}
              {approval.status === "pending" && approval.requested_by === context?.user_id && !selfApprovalAllowed ? <div className="form-footnote">You submitted this request. A separate authorised approver must decide it.</div> : null}
            </article>
          );
        })}
      </div>

      <div className="module-list-heading policy-list-heading"><div><span className="eyebrow">ACTIVE CONTROLS</span><h2>Workspace policy rules <span className="count-chip">{rules.length}</span></h2></div></div>
      {rules.length ? <div className="policy-rule-list">{rules.map((rule) => <div className="policy-rule-row" key={rule.id}><span className={rule.enabled ? "status-dot" : "status-dot status-dot-muted"} /><strong>{rule.action_key}</strong><span>{rule.effect.replace("_", " ")}</span><span>{rule.risk_level}</span><span>{rule.required_approvals} approval(s)</span></div>)}</div> : <div className="module-empty-state compact-empty"><Icon name="lock" size={21} /><strong>No policy rules configured</strong><span>Requests for actions without an enabled rule are denied.</span></div>}
    </div>
  );
}
