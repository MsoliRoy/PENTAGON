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

interface GitHubConnectionStatus {
  state: "not_configured" | "credentials_configured";
  access_mode: "read_only";
  repositories: string[];
  note: string;
}

interface GitHubPullRequest {
  number: number;
  title: string;
  state: "open" | "closed";
  draft: boolean;
  merged: boolean;
  head_branch: string;
  base_branch: string;
  created_at: string;
  updated_at: string;
  url: string;
}

interface GitHubWorkflowRun {
  id: number;
  name: string;
  event: string;
  status: string;
  conclusion: string | null;
  branch: string;
  created_at: string;
  updated_at: string;
  url: string;
}

interface GitHubEvidence {
  repository: string;
  pullRequests: GitHubPullRequest[];
  workflowRuns: GitHubWorkflowRun[];
}

interface OxcartConnectionStatus {
  state: "not_configured" | "credentials_configured";
  access_mode: "read_only";
  note: string;
}

interface OxcartOverview {
  generated_at: string;
  projects_total: number;
  projects_by_status: Record<string, number>;
  work_items_total: number;
  work_items_by_status: Record<string, number>;
  work_items_by_priority: Record<string, number>;
}

interface OxcartProject {
  id: string;
  name: string;
  status: string;
  priority: string;
  created_at: string;
  updated_at: string;
}

interface OxcartWorkItem {
  id: string;
  title: string;
  work_type: string;
  status: string;
  priority: string;
  project_id: string | null;
  created_at: string;
}

interface OxcartEvidence {
  source: "oxcart";
  retrieved_at: string;
  overview: OxcartOverview;
  projects: OxcartProject[];
  work_items: OxcartWorkItem[];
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

function displayDate(value: string): string {
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? "Timestamp unavailable" : date.toLocaleString();
}

export function IntegrationRegistry() {
  const [items, setItems] = useState<IntegrationCatalogEntry[]>([]);
  const [canManage, setCanManage] = useState(false);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState("");
  const [error, setError] = useState("");
  const [githubStatus, setGithubStatus] = useState<GitHubConnectionStatus | null>(null);
  const [selectedRepository, setSelectedRepository] = useState("");
  const [githubEvidence, setGithubEvidence] = useState<GitHubEvidence | null>(null);
  const [githubLoading, setGithubLoading] = useState(false);
  const [githubError, setGithubError] = useState("");

  const [oxcartStatus, setOxcartStatus] = useState<OxcartConnectionStatus | null>(null);
  const [oxcartEvidence, setOxcartEvidence] = useState<OxcartEvidence | null>(null);
  const [oxcartLoading, setOxcartLoading] = useState(false);
  const [oxcartError, setOxcartError] = useState("");

  const refresh = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const [registryResponse, contextResponse, githubResponse, oxcartResponse] = await Promise.all([
        fetch("/api/integrations", { cache: "no-store" }),
        fetch("/api/context", { cache: "no-store" }),
        fetch("/api/integrations/github/status", { cache: "no-store" }),
        fetch("/api/integrations/oxcart/status", { cache: "no-store" }),
      ]);
      if (!registryResponse.ok) throw new Error(await errorMessage(registryResponse));
      setItems((await registryResponse.json()) as IntegrationCatalogEntry[]);
      if (contextResponse.ok) {
        const body = (await contextResponse.json()) as { context: ActiveContext | null };
        setCanManage(body.context?.permissions.includes("integration.manage") ?? false);
      } else {
        setCanManage(false);
      }
      if (githubResponse.ok) {
        setGithubStatus((await githubResponse.json()) as GitHubConnectionStatus);
      } else {
        setGithubStatus(null);
      }
      if (oxcartResponse.ok) {
        setOxcartStatus((await oxcartResponse.json()) as OxcartConnectionStatus);
      } else {
        setOxcartStatus(null);
      }
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Integration registry could not be loaded.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { void refresh(); }, [refresh]);

  async function inspectOxcartEvidence() {
    setOxcartLoading(true);
    setOxcartError("");
    setOxcartEvidence(null);
    try {
      const response = await fetch("/api/integrations/oxcart/evidence", { cache: "no-store" });
      if (!response.ok) throw new Error(await errorMessage(response));
      setOxcartEvidence((await response.json()) as OxcartEvidence);
    } catch (cause) {
      setOxcartError(cause instanceof Error ? cause.message : "OXCART evidence could not be retrieved.");
    } finally {
      setOxcartLoading(false);
    }
  }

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

  async function inspectGitHubRepository(repository: string) {
    const [owner, name] = repository.split("/", 2);
    if (!owner || !name) return;
    setSelectedRepository(repository);
    setGithubLoading(true);
    setGithubError("");
    setGithubEvidence(null);
    try {
      const base = `/api/integrations/github/${encodeURIComponent(owner)}/${encodeURIComponent(name)}`;
      const [pullResponse, workflowResponse] = await Promise.all([
        fetch(`${base}/pull-requests?state=all&per_page=20`, { cache: "no-store" }),
        fetch(`${base}/workflow-runs?per_page=20`, { cache: "no-store" }),
      ]);
      if (!pullResponse.ok) throw new Error(await errorMessage(pullResponse));
      if (!workflowResponse.ok) throw new Error(await errorMessage(workflowResponse));
      const [pullBody, workflowBody] = await Promise.all([
        pullResponse.json() as Promise<{ items: GitHubPullRequest[] }>,
        workflowResponse.json() as Promise<{ items: GitHubWorkflowRun[] }>,
      ]);
      setGithubEvidence({
        repository,
        pullRequests: pullBody.items,
        workflowRuns: workflowBody.items,
      });
    } catch (cause) {
      setGithubError(cause instanceof Error ? cause.message : "GitHub evidence could not be retrieved.");
    } finally {
      setGithubLoading(false);
    }
  }

  return (
    <div className="workspace-module">
      <div className="governance-notice">
        <Icon name="lock" size={17} />
        <div>
          <strong>Workspace plans with a controlled GitHub read connector</strong>
          <span>GitHub can expose allowlisted pull-request and workflow metadata using short-lived, repository-scoped read tokens. Other systems remain planning entries; no write operations or autonomous external actions are enabled.</span>
        </div>
      </div>

      {error ? <div className="inline-error" role="alert">{error}</div> : null}

      {githubStatus ? (
        <section className="workspace-module">
          <div className="module-list-heading">
            <div>
              <span className="eyebrow">READ-ONLY SOURCE / GITHUB</span>
              <h2>Repository evidence</h2>
            </div>
            <span className={"state-pill " + (githubStatus.state === "credentials_configured" ? "state-planned" : "state-blocked")}>
              {githubStatus.state === "credentials_configured" ? "credentials configured — unverified" : "credentials required"}
            </span>
          </div>
          <p>{githubStatus.note}</p>
          {githubStatus.state === "credentials_configured" ? (
            <>
              <div className="agent-grid">
                {githubStatus.repositories.map((repository) => (
                  <article className="agent-card" key={repository}>
                    <div className="agent-card-top">
                      <div className="agent-avatar"><Icon name="globe" size={20} /></div>
                      <span className="state-pill">read only</span>
                    </div>
                    <h3>{repository}</h3>
                    <p>Pull-request and GitHub Actions metadata only. No source files, comments, user profiles or secrets are retrieved.</p>
                    <div className="agent-card-actions">
                      <button
                        className="quiet-action"
                        type="button"
                        onClick={() => void inspectGitHubRepository(repository)}
                        disabled={githubLoading}
                      >
                        <Icon name="activity" size={14} />
                        {githubLoading && selectedRepository === repository ? "Loading evidence…" : "Inspect repository evidence"}
                      </button>
                    </div>
                  </article>
                ))}
              </div>
              {githubLoading ? <div className="module-loading">Retrieving allowlisted GitHub metadata…</div> : null}
              {githubError ? <div className="inline-error" role="alert">{githubError}</div> : null}
              {githubEvidence ? (
                <div className="agent-grid">
                  <article className="agent-card">
                    <h3>Pull requests — {githubEvidence.repository}</h3>
                    {githubEvidence.pullRequests.length === 0 ? <p>No pull requests were returned.</p> : (
                      <div className="agent-requested-tools">
                        {githubEvidence.pullRequests.map((item) => (
                          <div key={item.number}>
                            <strong>#{item.number} {item.title}</strong>
                            <span>{item.state}{item.draft ? " · draft" : ""}{item.merged ? " · merged" : ""} · {item.head_branch} → {item.base_branch}</span>
                            <span>Updated {displayDate(item.updated_at)}</span>
                            <a href={item.url} target="_blank" rel="noopener noreferrer">Open on GitHub</a>
                          </div>
                        ))}
                      </div>
                    )}
                  </article>
                  <article className="agent-card">
                    <h3>Workflow runs — {githubEvidence.repository}</h3>
                    {githubEvidence.workflowRuns.length === 0 ? <p>No workflow runs were returned.</p> : (
                      <div className="agent-requested-tools">
                        {githubEvidence.workflowRuns.map((item) => (
                          <div key={item.id}>
                            <strong>{item.name} · #{item.id}</strong>
                            <span>{item.status}{item.conclusion ? " · " + item.conclusion : ""} · {item.event}</span>
                            <span>{item.branch} · {displayDate(item.updated_at)}</span>
                            <a href={item.url} target="_blank" rel="noopener noreferrer">Open workflow run</a>
                          </div>
                        ))}
                      </div>
                    )}
                  </article>
                </div>
              ) : null}
            </>
          ) : null}
        </section>
      ) : null}

      {oxcartStatus ? (
        <section className="workspace-module">
          <div className="module-list-heading">
            <div>
              <span className="eyebrow">READ-ONLY SOURCE / OXCART</span>
              <h2>Operating platform evidence</h2>
            </div>
            <span className={"state-pill " + (oxcartStatus.state === "credentials_configured" ? "state-planned" : "state-blocked")}>
              {oxcartStatus.state === "credentials_configured" ? "credentials configured — unverified" : "credentials required"}
            </span>
          </div>
          <p>{oxcartStatus.note}</p>
          {oxcartStatus.state === "credentials_configured" ? (
            <>
              <div className="agent-card-actions">
                <button
                  className="quiet-action"
                  type="button"
                  onClick={() => void inspectOxcartEvidence()}
                  disabled={oxcartLoading}
                >
                  <Icon name="activity" size={14} />
                  {oxcartLoading ? "Retrieving evidence…" : "Inspect OXCART operating evidence"}
                </button>
              </div>
              {oxcartLoading ? <div className="module-loading">Reading OXCART operational metadata…</div> : null}
              {oxcartError ? <div className="inline-error" role="alert">{oxcartError}</div> : null}
              {oxcartEvidence ? (
                <>
                  <div className="agent-grid">
                    <article className="agent-card">
                      <div className="eyebrow">PORTFOLIO DELIVERY SUMMARY</div>
                      <div className="agent-capabilities">
                        <span>{oxcartEvidence.overview.projects_total} projects</span>
                        <span>{oxcartEvidence.overview.work_items_total} work items</span>
                      </div>
                      <h3>Projects by status</h3>
                      <div className="agent-requested-tools">
                        {Object.entries(oxcartEvidence.overview.projects_by_status).map(([key, value]) => (
                          <div key={key}><strong>{readinessLabel(key)}</strong><span>{value}</span></div>
                        ))}
                      </div>
                      <h3>Work items by status</h3>
                      <div className="agent-requested-tools">
                        {Object.entries(oxcartEvidence.overview.work_items_by_status).map(([key, value]) => (
                          <div key={key}><strong>{readinessLabel(key)}</strong><span>{value}</span></div>
                        ))}
                      </div>
                      <h3>Work items by priority</h3>
                      <div className="agent-requested-tools">
                        {Object.entries(oxcartEvidence.overview.work_items_by_priority).map(([key, value]) => (
                          <div key={key}><strong>{readinessLabel(key)}</strong><span>{value}</span></div>
                        ))}
                      </div>
                      <span>Source updated {displayDate(oxcartEvidence.overview.generated_at)}</span>
                      <span>Retrieved {displayDate(oxcartEvidence.retrieved_at)}</span>
                    </article>
                    <article className="agent-card">
                      <h3>Recent project metadata</h3>
                      {oxcartEvidence.projects.length === 0 ? <p>No project metadata returned.</p> : (
                        <div className="agent-requested-tools">
                          {oxcartEvidence.projects.map((item) => (
                            <div key={item.id}>
                              <strong>{item.name}</strong>
                              <span>{readinessLabel(item.status)} · {readinessLabel(item.priority)}</span>
                              <span>Updated {displayDate(item.updated_at)}</span>
                            </div>
                          ))}
                        </div>
                      )}
                    </article>
                    <article className="agent-card">
                      <h3>Recent work-item metadata</h3>
                      {oxcartEvidence.work_items.length === 0 ? <p>No work-item metadata returned.</p> : (
                        <div className="agent-requested-tools">
                          {oxcartEvidence.work_items.map((item) => (
                            <div key={item.id}>
                              <strong>{item.title}</strong>
                              <span>{readinessLabel(item.work_type)} · {readinessLabel(item.status)} · {readinessLabel(item.priority)}</span>
                              <span>Created {displayDate(item.created_at)}</span>
                            </div>
                          ))}
                        </div>
                      )}
                    </article>
                  </div>
                  <p>Read-only evidence only. No finance, customer, HR, agent prompt, approval or task-dispatch data is exposed.</p>
                </>
              ) : null}
            </>
          ) : null}
        </section>
      ) : null}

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
