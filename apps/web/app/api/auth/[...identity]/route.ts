import { cookies } from "next/headers";
import { NextResponse } from "next/server";

import { apiBaseUrl, SESSION_COOKIE } from "@/lib/server-api";

const REFRESH_COOKIE = "pentagon_refresh";
type RouteContext = { params: Promise<{ identity: string[] }> };
type RotatedTokens = {
  access_token: string;
  expires_in: number;
  refresh_token: string;
  refresh_expires_in: number;
};

type Rotation =
  | { state: "ok"; value: RotatedTokens }
  | { state: "invalid" }
  | { state: "unavailable" };

async function rotate(token: string): Promise<Rotation> {
  try {
    const upstream = await fetch(`${apiBaseUrl()}/api/v1/auth/refresh`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ refresh_token: token }),
      cache: "no-store",
    });
    if (upstream.status === 401) return { state: "invalid" };
    if (!upstream.ok) return { state: "unavailable" };
    const value = (await upstream.json()) as RotatedTokens;
    if (!value.access_token || !value.refresh_token) return { state: "unavailable" };
    return { state: "ok", value };
  } catch {
    return { state: "unavailable" };
  }
}

function clearCookies(response: NextResponse): void {
  for (const key of [SESSION_COOKIE, REFRESH_COOKIE]) {
    response.cookies.set(key, "", {
      httpOnly: true,
      secure: process.env.NODE_ENV === "production",
      sameSite: "lax",
      path: "/",
      maxAge: 0,
    });
  }
}

function attachCookies(response: NextResponse, tokens: RotatedTokens): void {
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

async function forward(request: Request, context: RouteContext): Promise<NextResponse> {
  const { identity } = await context.params;
  if (
    !identity?.length ||
    identity.some((part) => !/^[A-Za-z0-9_-]+$/.test(part)) ||
    !(identity[0] === "reauth" || identity[0] === "passkeys" || identity[0] === "recovery-codes" || identity[0] === "sessions")
  ) {
    return NextResponse.json({ detail: "Identity route not found." }, { status: 404 });
  }

  const method = request.method.toUpperCase();
  const route = identity.join("/");
  const allowed =
    (route === "reauth" && method === "POST") ||
    (route === "passkeys" && method === "GET") ||
    (route === "recovery-codes" && method === "POST") ||
    (route === "recovery-codes/verify" && method === "POST") ||
    (route === "sessions" && method === "GET") ||
    (identity.length === 2 && identity[0] === "sessions" && method === "DELETE") ||
    (route === "passkeys/registration/options" && method === "POST") ||
    (route === "passkeys/registration/verify" && method === "POST") ||
    (route === "passkeys/authentication/options" && method === "POST") ||
    (route === "passkeys/authentication/verify" && method === "POST") ||
    (identity.length === 2 && identity[0] === "passkeys" && method === "DELETE");
  if (!allowed) return NextResponse.json({ detail: "Identity route not found." }, { status: 404 });

  const cookieStore = await cookies();
  let accessToken = cookieStore.get(SESSION_COOKIE)?.value ?? null;
  const refreshToken = cookieStore.get(REFRESH_COOKIE)?.value ?? null;
  let rotated: RotatedTokens | null = null;

  if (!accessToken && refreshToken) {
    const result = await rotate(refreshToken);
    if (result.state === "ok") {
      rotated = result.value;
      accessToken = rotated.access_token;
    } else if (result.state === "invalid") {
      const response = NextResponse.json({ detail: "Session expired. Sign in again." }, { status: 401 });
      clearCookies(response);
      return response;
    } else {
      return NextResponse.json({ detail: "Session service is temporarily unavailable." }, { status: 503 });
    }
  }

  if (!accessToken) {
    const response = NextResponse.json({ detail: "Authentication required." }, { status: 401 });
    clearCookies(response);
    return response;
  }

  const target = `${apiBaseUrl()}/api/v1/auth/${route}`;
  const body = method === "GET" ? undefined : await request.text();
  const send = (token: string) =>
    fetch(target, {
      method,
      headers: {
        Authorization: `Bearer ${token}`,
        ...(body ? { "Content-Type": "application/json" } : {}),
      },
      body,
      cache: "no-store",
    });

  try {
    let upstream = await send(accessToken);
    if (upstream.status === 401 && refreshToken && !rotated) {
      const result = await rotate(refreshToken);
      if (result.state === "ok") {
        rotated = result.value;
        upstream = await send(rotated.access_token);
      } else if (result.state === "invalid") {
        const response = NextResponse.json({ detail: "Session expired. Sign in again." }, { status: 401 });
        clearCookies(response);
        return response;
      } else {
        return NextResponse.json({ detail: "Session refresh is temporarily unavailable." }, { status: 503 });
      }
    }

    const correlationId = upstream.headers.get("x-correlation-id");
    const retryAfter = upstream.headers.get("retry-after");
    const response = new NextResponse(await upstream.text(), {
      status: upstream.status,
      headers: {
        "Content-Type": upstream.headers.get("content-type") ?? "application/json",
        "Cache-Control": "no-store",
        ...(correlationId ? { "X-Correlation-ID": correlationId } : {}),
        ...(retryAfter ? { "Retry-After": retryAfter } : {}),
      },
    });
    if (rotated) attachCookies(response, rotated);
    if (upstream.status === 401) clearCookies(response);
    return response;
  } catch {
    return NextResponse.json({ detail: "The identity service is unavailable." }, { status: 502 });
  }
}

export async function GET(request: Request, context: RouteContext) {
  return forward(request, context);
}

export async function POST(request: Request, context: RouteContext) {
  return forward(request, context);
}

export async function DELETE(request: Request, context: RouteContext) {
  return forward(request, context);
}
