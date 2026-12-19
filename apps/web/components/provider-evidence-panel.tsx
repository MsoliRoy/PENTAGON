"use client";

import { useEffect, useState } from "react";

type ApiError = { detail?: string; message?: string };

type GitHubStatus = {
  state: "not_configured" | "credentials_configured";
  access_mode: "read_only";
  repositories: string[];
  note: string;
};

type GitHubPullRequest = {
  number: number;
  title: string;
  state: "open" | "closed";
  draft: boolean;
  merged: boolean;
  head_branch: string;
  base_branch: string;
  updated_at: string;
  url: string;
};

type GitHubWorkflowRun = {
  id: number;
  name: string;
  event: string;
  status: string;
  conclusion: string | null;
  branch: string;
  updated_at: string;
  url: string;
};

type OxcartStatus = {
  state: "not_configured" | "credentials_configured";
  access_mode: "read_only";
  note: string;
};

type OxcartEvidence = {
  retrieved_at: string;
  overview: {
    generated_at: string;
    projects_total: number;
    projects_by_status: Record<string, number>;
    work_items_total: number;
    work_items_by_status: Record<string, number>;
    work_items_by_priority: Record<string, number>;
  };
  projects: Array<{
    id: string;
    name: string;
    status: string;
    priority: string;
    updated_at: string;
  }>;
  work_items: Array<{
    id: string;
    title: string;
    work_type: string;
    status: string;
    priority: string;
    created_at: string;
  }>;
};

async function responseError(response: Response): Promise<string> {
  try {
    const body = (await response.json()) as ApiError;
    return body.detail ?? body.message ?? `Request failed (${response.status}).`;
  } catch {
    return `Request failed (${response.status}).`;
  }
}

function displayDate(value: string): string {
  const parsed = new Date(value);
  return Number.isNaN(parsed.getTime()) ? "Timestamp unavailable" : parsed.toLocaleString();
}

function label(value: string): string {
  return value.replaceAll("_", " ");
}

export function ProviderEvidencePanel() {
  const [github, setGithub] = useState<GitHubStatus | null>(null);
  const [oxcart, setOxcart] = useState<OxcartStatus | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [selectedRepository, setSelectedRepository] = useState("");
  const [pullRequests, setPullRequests] = useState<GitHubPullRequest[]>([]);
  const [workflowRuns, setWorkflowRuns] = useState<GitHubWorkflowRun[]>([]);
  const [githubBusy, setGithubBusy] = useState(false);
  const [githubError, setGithubError] = useState("");
  const [oxcartEvidence, setOxcartEvidence] = useState<OxcartEvidence | null>(null);
  const [oxcartBusy, setOxcartBusy] = useState(false);
  const [oxcartError, setOxcartError] = useState("");

  useEffect(() => {
    let active = true;
    async function load() {
      setLoading(true);
      setError("");
      try {
        const [githubResponse, oxcartResponse] = await Promise.all([
          fetch("/api/integrations/github/status", { cache: "no-store" }),
          fetch("/api/integrations/oxcart/status", { cache: "no-store" }),
        ]);
        if (githubResponse.ok) {
          const body = (await githubResponse.json()) as GitHubStatus;
          if (active) setGithub(body);
        } else if (active) {
          setGithub(null);
          if (githubResponse.status === 403) {
            setError("Provider evidence requires workspace owner/admin permission and recent passkey verification.");
          }
        }
        if (oxcartResponse.ok) {
          const body = (await oxcartResponse.json()) as OxcartStatus;
          if (active) setOxcart(body);
        } else if (active) {
          setOxcart(null);
          if (oxcartResponse.status === 403) {
            setError("Provider evidence requires workspace owner/admin permission and recent passkey verification.");
          }
        }
      } catch (cause) {
        if (active) setError(cause instanceof Error ? cause.message : "Provider status is unavailable.");
      } finally {
        if (active) setLoading(false);
      }
    }
    void load();
    return () => { active = false; };
  }, []);

  async function inspectRepository(repository: string) {
    const [owner, name] = repository.split("/", 2);
    if (!owner || !name) return;
    setSelectedRepository(repository);
    setGithubBusy(true);
    setGithubError("");
    setPullRequests([]);
    setWorkflowRuns([]);
    try {
      const base = `/api/integrations/github/${encodeURIComponent(owner)}/${encodeURIComponent(name)}`;
      const [pullResponse, workflowResponse] = await Promise.all([
        fetch(`${base}/pull-requests?state=all&per_page=20`, { cache: "no-store" }),
        fetch(`${base}/workflow-runs?per_page=20`, { cache: "no-store" }),
      ]);
      if (!pullResponse.ok) throw new Error(await responseError(pullResponse));
      if (!workflowResponse.ok) throw new Error(await responseError(workflowResponse));
      const [pullBody, workflowBody] = await Promise.all([
        pullResponse.json() as Promise<{ items: GitHubPullRequest[] }>,
        workflowResponse.json() as Promise<{ items: GitHubWorkflowRun[] }>,
      ]);
      setPullRequests(pullBody.items);
      setWorkflowRuns(workflowBody.items);
    } catch (cause) {
      setGithubError(cause instanceof Error ? cause.message : "GitHub evidence could not be retrieved.");
    } finally {
      setGithubBusy(false);
    }
  }

  async function inspectOxcart() {
    setOxcartBusy(true);
    setOxcartError("");
    setOxcartEvidence(null);
    try {
      const response = await fetch("/api/integrations/oxcart/evidence", { cache: "no-store" });
      if (!response.ok) throw new Error(await responseError(response));
      setOxcartEvidence((await response.json()) as OxcartEvidence);
    } catch (cause) {
      setOxcartError(cause instanceof Error ? cause.message : "OXCART evidence could not be retrieved.");
    } finally {
      setOxcartBusy(false);
    }
  }

  if (loading) return <div className="module-loading">Checking provider boundaries…</div>;
  if (!github && !oxcart && !error) return null;

  return (
    <section className="workspace-module">
      <div className="module-list-heading">
        <div>
          <span className="eyebrow">CONTROLLED SOURCE EVIDENCE</span>
          <h2>Provider connections</h2>
        </div>
        <span className="state-pill">Read only</span>
      </div>
      <p>Provider reads require an active workspace registry boundary, an approved service identity and server-side credentials. This panel cannot write to source systems.</p>
      {error ? <div className="inline-error" role="alert">{error}</div> : null}

      {github ? (
        <div className="agent-card">
          <div className="module-list-heading">
            <div>
              <span className="eyebrow">SOURCE CONTROL</span>
              <h3>GitHub App</h3>
            </div>
            <span className={"state-pill " + (github.state === "credentials_configured" ? "state-planned" : "state-blocked")}>
              {github.state === "credentials_configured" ? "Configured — read only" : "Not connected"}
            </span>
          </div>
          <p>{github.note}</p>
          {github.state === "credentials_configured" ? (
            <div className="agent-grid">
              {github.repositories.map((repository) => (
                <article className="agent-card" key={repository}>
                  <h3>{repository}</h3>
                  <p>Allowlisted pull-request and workflow-run metadata.</p>
                  <button className="quiet-action" type="button" disabled={githubBusy} onClick={() => void inspectRepository(repository)}>
                    {githubBusy && selectedRepository === repository ? "Loading…" : "Inspect evidence"}
                  </button>
                </article>
              ))}
            </div>
          ) : null}
          {githubBusy ? <div className="module-loading">Retrieving GitHub evidence…</div> : null}
          {githubError ? <div className="inline-error" role="alert">{githubError}</div> : null}
          {selectedRepository && !githubBusy && !githubError ? (
            <div className="agent-grid">
              <article className="agent-card">
                <h3>Pull requests · {selectedRepository}</h3>
                {pullRequests.length === 0 ? <p>No pull requests returned.</p> : (
                  <div className="agent-requested-tools">
                    {pullRequests.map((item) => (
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
                <h3>Workflow runs · {selectedRepository}</h3>
                {workflowRuns.length === 0 ? <p>No workflow runs returned.</p> : (
                  <div className="agent-requested-tools">
                    {workflowRuns.map((item) => (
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
        </div>
      ) : null}

      {oxcart ? (
        <div className="agent-card">
          <div className="module-list-heading">
            <div>
              <span className="eyebrow">OPERATING PLATFORM</span>
              <h3>OXCART</h3>
            </div>
            <span className={"state-pill " + (oxcart.state === "credentials_configured" ? "state-planned" : "state-blocked")}>
              {oxcart.state === "credentials_configured" ? "Configured — read only" : "Not connected"}
            </span>
          </div>
          <p>{oxcart.note}</p>
          {oxcart.state === "credentials_configured" ? (
            <button className="quiet-action" type="button" disabled={oxcartBusy} onClick={() => void inspectOxcart()}>
              {oxcartBusy ? "Retrieving…" : "Inspect OXCART evidence"}
            </button>
          ) : null}
          {oxcartBusy ? <div className="module-loading">Retrieving OXCART evidence…</div> : null}
          {oxcartError ? <div className="inline-error" role="alert">{oxcartError}</div> : null}
          {oxcartEvidence ? (
            <div className="agent-grid">
              <article className="agent-card">
                <h3>Delivery overview</h3>
                <div className="agent-capabilities">
                  <span>{oxcartEvidence.overview.projects_total} projects</span>
                  <span>{oxcartEvidence.overview.work_items_total} work items</span>
                </div>
                <p>Source updated {displayDate(oxcartEvidence.overview.generated_at)}</p>
                <p>Retrieved {displayDate(oxcartEvidence.retrieved_at)}</p>
                <div className="agent-requested-tools">
                  {Object.entries(oxcartEvidence.overview.projects_by_status).map(([key, value]) => (
                    <div key={key}><strong>Projects · {label(key)}</strong><span>{value}</span></div>
                  ))}
                  {Object.entries(oxcartEvidence.overview.work_items_by_status).map(([key, value]) => (
                    <div key={key}><strong>Work items · {label(key)}</strong><span>{value}</span></div>
                  ))}
                </div>
              </article>
              <article className="agent-card">
                <h3>Recent projects</h3>
                <div className="agent-requested-tools">
                  {oxcartEvidence.projects.map((item) => (
                    <div key={item.id}><strong>{item.name}</strong><span>{label(item.status)} · {label(item.priority)}</span></div>
                  ))}
                </div>
              </article>
              <article className="agent-card">
                <h3>Recent work items</h3>
                <div className="agent-requested-tools">
                  {oxcartEvidence.work_items.map((item) => (
                    <div key={item.id}><strong>{item.title}</strong><span>{label(item.work_type)} · {label(item.status)} · {label(item.priority)}</span></div>
                  ))}
                </div>
              </article>
            </div>
          ) : null}
        </div>
      ) : null}
    </section>
  );
}
