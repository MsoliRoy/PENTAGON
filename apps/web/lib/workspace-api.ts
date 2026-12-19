import { cookies } from "next/headers";
import { NextResponse } from "next/server";

import { apiBaseUrl, SESSION_COOKIE } from "@/lib/server-api";

const ORG_COOKIE = "pentagon_organisation";
const WORKSPACE_COOKIE = "pentagon_workspace";
const REFRESH_COOKIE = "pentagon_refresh";

type RotatedTokens = {
  access_token: string;
  expires_in: number;
  refresh_token: string;
  refresh_expires_in: number;
};

type RotationResult =
  | { state: "ok"; tokens: RotatedTokens }
  | { state: "invalid" }
  | { state: "unavailable" };

async function rotate(refreshToken: string): Promise<RotationResult> {
  try {
    const response = await fetch(`${apiBaseUrl()}/api/v1/auth/refresh`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ refresh_token: refreshToken }),
      cache: "no-store",
    });
    if (response.status === 401) return { state: "invalid" };
    if (!response.ok) return { state: "unavailable" };
    const tokens = (await response.json()) as RotatedTokens;
    if (!tokens.access_token || !tokens.refresh_token) return { state: "unavailable" };
    return { state: "ok", tokens };
  } catch {
    return { state: "unavailable" };
  }
}

function clearAuthCookies(response: NextResponse): void {
  for (const name of [SESSION_COOKIE, REFRESH_COOKIE, ORG_COOKIE, WORKSPACE_COOKIE]) {
    response.cookies.set(name, "", {
      httpOnly: true,
      secure: process.env.NODE_ENV === "production",
      sameSite: "lax",
      path: "/",
      maxAge: 0,
    });
  }
}

function attachRotatedCookies(response: NextResponse, tokens: RotatedTokens): void {
  const options = {
    httpOnly: true,
    secure: process.env.NODE_ENV === "production",
    sameSite: "lax" as const,
    path: "/",
  };
  response.cookies.set(SESSION_COOKIE, tokens.access_token, {
    ...options,
    maxAge: tokens.expires_in,
  });
  response.cookies.set(REFRESH_COOKIE, tokens.refresh_token, {
    ...options,
    maxAge: tokens.refresh_expires_in,
  });
}

export async function proxyWorkspaceApi(request: Request, apiPath: string): Promise<NextResponse> {
  const cookieStore = await cookies();
  let accessToken = cookieStore.get(SESSION_COOKIE)?.value ?? null;
  const refreshToken = cookieStore.get(REFRESH_COOKIE)?.value ?? null;
  const organisationId = cookieStore.get(ORG_COOKIE)?.value;
  const workspaceId = cookieStore.get(WORKSPACE_COOKIE)?.value;

  if (
    !organisationId || !/^[0-9a-f-]{36}$/i.test(organisationId) ||
    !workspaceId || !/^[0-9a-f-]{36}$/i.test(workspaceId)
  ) {
    return NextResponse.json({ detail: "Select an authorised workspace first." }, { status: 409 });
  }

  let rotated: RotatedTokens | null = null;
  if (!accessToken && refreshToken) {
    const rotation = await rotate(refreshToken);
    if (rotation.state === "ok") {
      rotated = rotation.tokens;
      accessToken = rotated.access_token;
    } else if (rotation.state === "invalid") {
      const response = NextResponse.json({ detail: "Session expired. Sign in again." }, { status: 401 });
      clearAuthCookies(response);
      return response;
    } else {
      return NextResponse.json({ detail: "Session service is temporarily unavailable." }, { status: 503 });
    }
  }

  if (!accessToken) {
    const response = NextResponse.json({ detail: "Authentication required." }, { status: 401 });
    clearAuthCookies(response);
    return response;
  }

  const incomingUrl = new URL(request.url);
  const target = new URL(`/api/v1/${apiPath.replace(/^\/+/, "")}${incomingUrl.search}`, apiBaseUrl());
  const method = request.method.toUpperCase();
  const body = method === "GET" || method === "HEAD" ? undefined : await request.text();

  try {
    const send = async (token: string) => fetch(target, {
      method,
      headers: {
        Authorization: `Bearer ${token}`,
        "X-Organisation-ID": organisationId,
        "X-Workspace-ID": workspaceId,
        ...(body ? { "Content-Type": request.headers.get("content-type") ?? "application/json" } : {}),
      },
      body,
      cache: "no-store",
    });

    let upstream = await send(accessToken);
    if (upstream.status === 401 && refreshToken && !rotated) {
      const rotation = await rotate(refreshToken);
      if (rotation.state === "ok") {
        rotated = rotation.tokens;
        upstream = await send(rotated.access_token);
      } else if (rotation.state === "unavailable") {
        return NextResponse.json({ detail: "Session refresh is temporarily unavailable." }, { status: 503 });
      } else {
        const response = NextResponse.json({ detail: "Session expired. Sign in again." }, { status: 401 });
        clearAuthCookies(response);
        return response;
      }
    }

    const responseBody = await upstream.text();
    const correlationId = upstream.headers.get("x-correlation-id");
    const retryAfter = upstream.headers.get("retry-after");
    const response = new NextResponse(responseBody, {
      status: upstream.status,
      headers: {
        "Content-Type": upstream.headers.get("content-type") ?? "application/json",
        "Cache-Control": "no-store",
        ...(correlationId ? { "X-Correlation-ID": correlationId } : {}),
        ...(retryAfter ? { "Retry-After": retryAfter } : {}),
      },
    });
    if (rotated) attachRotatedCookies(response, rotated);
    if (upstream.status === 401) clearAuthCookies(response);
    return response;
  } catch {
    return NextResponse.json({ detail: "The workspace API is unavailable." }, { status: 502 });
  }
}
