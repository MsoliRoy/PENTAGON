"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useCallback, useEffect, useMemo, useState, type ReactNode } from "react";

import { Icon, type IconName } from "@/components/icon";
import type { ActiveContext, Organisation, SessionPayload, Workspace } from "@/lib/types";

const navigation: { label: string; href: string; icon: IconName; group: string }[] = [
  { label: "Overview", href: "/overview", icon: "grid", group: "COMMAND" },
  { label: "Objectives", href: "/objectives", icon: "target", group: "INTELLIGENCE" },
  { label: "Foresight", href: "/foresight", icon: "sparkles", group: "INTELLIGENCE" },
  { label: "Agent workforce", href: "/agents", icon: "bot", group: "INTELLIGENCE" },
  { label: "Engineering Intelligence", href: "/engineering", icon: "activity", group: "INTELLIGENCE" },
  { label: "Approvals", href: "/approvals", icon: "shield-check", group: "GOVERNANCE" },
  { label: "Activity", href: "/activity", icon: "activity", group: "GOVERNANCE" },
  { label: "Integrations", href: "/integrations", icon: "plug", group: "ECOSYSTEM" },
  { label: "Settings", href: "/settings", icon: "settings", group: "ECOSYSTEM" },
];

interface ConsoleShellProps {
  initialSession: SessionPayload;
  initialContext?: ActiveContext | null;
  children: ReactNode;
}

export function ConsoleShell({ initialSession, initialContext = null, children }: ConsoleShellProps) {
  const pathname = usePathname();
  const router = useRouter();
  const [mobileOpen, setMobileOpen] = useState(false);
  const [organisationId, setOrganisationId] = useState(initialContext?.organisation_id ?? "");
  const [workspaceId, setWorkspaceId] = useState(initialContext?.workspace_id ?? "");
  const [workspaces, setWorkspaces] = useState<Workspace[]>([]);
  const [activeContext, setActiveContext] = useState<ActiveContext | null>(initialContext);
  const [contextLoading, setContextLoading] = useState(!initialContext);
  const [contextError, setContextError] = useState("");

  const organisation = useMemo(
    () => initialSession.organisations.find((item) => item.id === organisationId) ?? null,
    [initialSession.organisations, organisationId],
  );
  const workspace = useMemo(
    () => workspaces.find((item) => item.id === workspaceId) ?? null,
    [workspaces, workspaceId],
  );

  const fetchWorkspaces = useCallback(async (id: string) => {
    const response = await fetch(`/api/organisations/${id}/workspaces`, { cache: "no-store" });
    if (!response.ok) throw new Error("Workspace access could not be verified.");
    return (await response.json()) as Workspace[];
  }, []);

  const activateContext = useCallback(async (orgId: string, wsId: string) => {
    const response = await fetch("/api/context", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ organisation_id: orgId, workspace_id: wsId }),
    });
    const result = (await response.json()) as { context?: ActiveContext; message?: string };
    if (!response.ok || !result.context) {
      throw new Error(result.message ?? "This workspace is not available to your account.");
    }
    setOrganisationId(orgId);
    setWorkspaceId(wsId);
    setActiveContext(result.context);
    setContextError("");
    router.refresh();
  }, [router]);

  useEffect(() => {
    let cancelled = false;

    async function initialise() {
      // If the server already resolved an authorised context, avoid the
      // "No workspaces" flash and only refresh the workspace list.
      if (initialContext) {
        try {
          const available = await fetchWorkspaces(initialContext.organisation_id);
          if (!cancelled) {
            setWorkspaces(available);
            setContextError("");
          }
        } catch (error) {
          if (!cancelled) {
            setContextError(error instanceof Error ? error.message : "Workspace context could not be loaded.");
          }
        } finally {
          if (!cancelled) setContextLoading(false);
        }
        return;
      }

      setContextLoading(true);
      try {
        const savedResponse = await fetch("/api/context", { cache: "no-store" });
        const saved = (await savedResponse.json()) as {
          context: ActiveContext | null;
          organisation_id: string | null;
          workspace_id: string | null;
        };

        if (
          !cancelled &&
          saved.context &&
          saved.organisation_id &&
          saved.workspace_id &&
          initialSession.organisations.some((item) => item.id === saved.organisation_id)
        ) {
          const available = await fetchWorkspaces(saved.organisation_id);
          if (cancelled) return;
          setWorkspaces(available);
          if (available.some((item) => item.id === saved.workspace_id)) {
            setOrganisationId(saved.organisation_id);
            setWorkspaceId(saved.workspace_id);
            setActiveContext(saved.context);
            return;
          }
        }

        const firstOrganisation = initialSession.organisations[0];
        if (!firstOrganisation) {
          setContextError("No active organisation membership was found for this account.");
          return;
        }

        const available = await fetchWorkspaces(firstOrganisation.id);
        if (cancelled) return;
        setWorkspaces(available);
        setOrganisationId(firstOrganisation.id);

        if (available.length > 0) {
          await activateContext(firstOrganisation.id, available[0].id);
        } else {
          setContextError("This organisation has no active workspaces assigned to your account.");
        }
      } catch (error) {
        if (!cancelled) {
          setContextError(error instanceof Error ? error.message : "Workspace context could not be loaded.");
        }
      } finally {
        if (!cancelled) setContextLoading(false);
      }
    }

    void initialise();
    return () => {
      cancelled = true;
    };
  }, [activateContext, fetchWorkspaces, initialSession.organisations]);

  async function changeOrganisation(nextId: string) {
    if (!nextId || nextId === organisationId) return;
    setContextLoading(true);
    setContextError("");
    setActiveContext(null);
    try {
      const nextWorkspaces = await fetchWorkspaces(nextId);
      setWorkspaces(nextWorkspaces);
      setOrganisationId(nextId);
      if (nextWorkspaces.length > 0) {
        await activateContext(nextId, nextWorkspaces[0].id);
      } else {
        await fetch("/api/context", { method: "DELETE" });
        setWorkspaceId("");
        setContextError("No active workspaces are assigned in this organisation.");
      }
    } catch (error) {
      setContextError(error instanceof Error ? error.message : "The organisation could not be selected.");
    } finally {
      setContextLoading(false);
    }
  }

  async function changeWorkspace(nextId: string) {
    if (!organisationId || !nextId || nextId === workspaceId) return;
    setContextLoading(true);
    setContextError("");
    try {
      await activateContext(organisationId, nextId);
    } catch (error) {
      setContextError(error instanceof Error ? error.message : "The workspace could not be selected.");
    } finally {
      setContextLoading(false);
    }
  }

  async function logout() {
    await fetch("/api/auth/logout", { method: "POST" });
    window.location.assign("/login");
  }

  const displayName = initialSession.user.display_name || initialSession.user.email;
  const initials = displayName
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((part) => part[0]?.toUpperCase())
    .join("");

  return (
    <div className="console-root">
      <aside className={`sidebar ${mobileOpen ? "sidebar-open" : ""}`}>
        <div className="sidebar-brand">
          <div className="brand-mark small">P</div>
          <div className="sidebar-brand-copy">
            <strong>PENTAGON</strong>
            <span>EXECUTIVE INTELLIGENCE</span>
          </div>
          <button className="icon-button sidebar-close" onClick={() => setMobileOpen(false)} aria-label="Close navigation">
            <Icon name="close" />
          </button>
        </div>

        <div className="workspace-card">
          <div className="workspace-card-label"><span className="status-dot" /> ACTIVE ENVIRONMENT</div>
          <div className="workspace-card-name">{organisation?.legal_name ?? "Workspace unavailable"}</div>
          <div className="workspace-card-meta">{workspace?.name ?? "Select an authorised workspace"}</div>
        </div>

        <nav className="sidebar-nav" aria-label="Main navigation">
          {["COMMAND", "INTELLIGENCE", "GOVERNANCE", "ECOSYSTEM"].map((group) => (
            <div className="nav-group" key={group}>
              <div className="nav-group-label">{group}</div>
              {navigation.filter((item) => item.group === group).map((item) => {
                const active = pathname === item.href || (item.href !== "/overview" && pathname.startsWith(item.href));
                return (
                  <Link
                    key={item.href}
                    href={item.href}
                    className={`nav-item ${active ? "nav-item-active" : ""}`}
                    onClick={() => setMobileOpen(false)}
                    aria-current={active ? "page" : undefined}
                  >
                    <Icon name={item.icon} size={17} />
                    <span>{item.label}</span>
                    {item.href === "/approvals" ? <span className="nav-subtle-dot" /> : null}
                  </Link>
                );
              })}
            </div>
          ))}
        </nav>

        <div className="sidebar-bottom">
          <div className="governance-card">
            <div className="governance-card-icon"><Icon name="shield-check" size={16} /></div>
            <div>
              <strong>Governed execution</strong>
              <span>Human authority retained</span>
            </div>
          </div>
          <div className="sidebar-user">
            <div className="avatar">{initials || "U"}</div>
            <div className="sidebar-user-copy">
              <strong>{displayName}</strong>
              <span>{initialSession.user.email}</span>
            </div>
            <button className="icon-button logout-button" onClick={logout} aria-label="Sign out" title="Sign out">
              <Icon name="log-out" size={16} />
            </button>
          </div>
        </div>
      </aside>

      {mobileOpen ? <button className="mobile-scrim" onClick={() => setMobileOpen(false)} aria-label="Close navigation overlay" /> : null}

      <div className="console-main">
        <header className="topbar">
          <div className="topbar-left">
            <button className="icon-button mobile-menu" onClick={() => setMobileOpen(true)} aria-label="Open navigation">
              <Icon name="menu" />
            </button>
            <div className="breadcrumb"><span>ROY AI GROUP</span><Icon name="chevron-right" size={13} /><strong>{navigation.find((item) => pathname === item.href || (item.href !== "/overview" && pathname.startsWith(item.href)))?.label ?? "Command"}</strong></div>
          </div>
          <div className="topbar-right">
            <div className="secure-indicator"><span className="status-dot" /> SECURE SESSION</div>
            <div className="context-selectors">
              <label className="sr-only" htmlFor="organisation-select">Organisation</label>
              <select
                id="organisation-select"
                value={organisationId}
                onChange={(event) => void changeOrganisation(event.target.value)}
                disabled={initialSession.organisations.length === 0 || contextLoading}
                aria-label="Select organisation"
              >
                {initialSession.organisations.length === 0 ? <option value="">No organisations</option> : null}
                {initialSession.organisations.map((item) => (
                  <option key={item.id} value={item.id}>{item.legal_name}</option>
                ))}
              </select>
              <label className="sr-only" htmlFor="workspace-select">Workspace</label>
              <select
                id="workspace-select"
                value={workspaceId}
                onChange={(event) => void changeWorkspace(event.target.value)}
                disabled={workspaces.length === 0 || contextLoading}
                aria-label="Select workspace"
              >
                {workspaces.length === 0 ? <option value="">No workspaces</option> : null}
                {workspaces.map((item) => (
                  <option key={item.id} value={item.id}>{item.name}</option>
                ))}
              </select>
            </div>
            <div className="topbar-avatar" title={displayName}>{initials || "U"}</div>
          </div>
        </header>

        {contextError ? (
          <div className="context-alert" role="status">
            <Icon name="lock" size={16} />
            <span>{contextError}</span>
          </div>
        ) : null}

        <div className="content-wrap">
          {contextLoading ? (
            <div className="context-verification"><span className="status-dot" /> Verifying organisation and workspace access…</div>
          ) : activeContext ? (
            children
          ) : (
            <div className="context-unavailable"><Icon name="lock" size={22} /><strong>No active workspace context</strong><span>{contextError || "Select an organisation and workspace you are authorised to access."}</span></div>
          )}
        </div>
        <footer className="console-footer">
          <span>PENTAGON <i /> PRIVATE EXECUTIVE ENVIRONMENT</span>
          <span>{activeContext ? `ROLE: ${activeContext.workspace_role.toUpperCase()}` : contextLoading ? "VERIFYING CONTEXT…" : "NO ACTIVE CONTEXT"}</span>
        </footer>
      </div>
    </div>
  );
}
