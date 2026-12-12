import { cookies } from "next/headers";

import type { Organisation, User } from "@/lib/types";

const SESSION_COOKIE = "pentagon_session";

export function apiBaseUrl(): string {
  return (process.env.PENTAGON_API_URL ?? "http://127.0.0.1:8000").replace(/\/$/, "");
}

export async function getSessionToken(): Promise<string | null> {
  const cookieStore = await cookies();
  return cookieStore.get(SESSION_COOKIE)?.value ?? null;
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
