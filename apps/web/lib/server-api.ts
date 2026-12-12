import { cookies } from "next/headers";

import type { ActiveContext, Organisation, User } from "@/lib/types";

const SESSION_COOKIE = "pentagon_session";
const ORG_COOKIE = "pentagon_organisation";
const WORKSPACE_COOKIE = "pentagon_workspace";

export function apiBaseUrl(): string {
  return (process.env.PENTAGON_API_URL ?? "http://127.0.0.1:8000").replace(/\/$/, "");
}

export async function getSessionToken(): Promise<string | null> {
  const cookieStore = await cookies();
  return cookieStore.get(SESSION_COOKIE)?.value ?? null;
}

export async function getActiveWorkspaceContext(): Promise<ActiveContext | null> {
  const cookieStore = await cookies();
  const token = cookieStore.get(SESSION_COOKIE)?.value;
  const organisationId = cookieStore.get(ORG_COOKIE)?.value;
  const workspaceId = cookieStore.get(WORKSPACE_COOKIE)?.value;
  if (!token || !organisationId || !workspaceId) return null;
  try {
    const response = await fetch(`${apiBaseUrl()}/api/v1/context`, {
      headers: {
        Authorization: `Bearer ${token}`,
        "X-Organisation-ID": organisationId,
        "X-Workspace-ID": workspaceId,
      },
      cache: "no-store",
    });
    return response.ok ? ((await response.json()) as ActiveContext) : null;
  } catch {
    return null;
  }
}

export async function getWorkspaceApiData<T>(path: string): Promise<T | null> {
  const cookieStore = await cookies();
  const token = cookieStore.get(SESSION_COOKIE)?.value;
  const organisationId = cookieStore.get(ORG_COOKIE)?.value;
  const workspaceId = cookieStore.get(WORKSPACE_COOKIE)?.value;
  if (!token || !organisationId || !workspaceId) return null;
  try {
    const response = await fetch(`${apiBaseUrl()}/api/v1/${path.replace(/^\/+/, "")}`, {
      headers: {
        Authorization: `Bearer ${token}`,
        "X-Organisation-ID": organisationId,
        "X-Workspace-ID": workspaceId,
      },
      cache: "no-store",
    });
    return response.ok ? ((await response.json()) as T) : null;
  } catch {
    return null;
  }
}

export async function getServerSession(): Promise<{
  user: User;
  organisations: Organisation[];
} | null> {
  const token = await getSessionToken();
  if (!token) return null;
  const headers = { Authorization: `Bearer ${token}` };
  try {
    const [userResponse, organisationsResponse] = await Promise.all([
      fetch(`${apiBaseUrl()}/api/v1/me`, { headers, cache: "no-store" }),
      fetch(`${apiBaseUrl()}/api/v1/organisations`, { headers, cache: "no-store" }),
    ]);
    if (!userResponse.ok) return null;
    const user = (await userResponse.json()) as User;
    const organisations = organisationsResponse.ok
      ? ((await organisationsResponse.json()) as Organisation[])
      : [];
    return { user, organisations };
  } catch {
    return null;
  }
}

export { SESSION_COOKIE };
