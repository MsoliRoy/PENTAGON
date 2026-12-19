import { cookies } from "next/headers";
import { NextResponse } from "next/server";

import { apiBaseUrl, SESSION_COOKIE } from "@/lib/server-api";

const REFRESH_COOKIE = "pentagon_refresh";

type TokenResponse = {
  access_token: string;
  expires_in: number;
  refresh_token: string;
  refresh_expires_in: number;
};

function clearAuth(response: NextResponse): NextResponse {
  for (const name of [SESSION_COOKIE, REFRESH_COOKIE, "pentagon_organisation", "pentagon_workspace"]) {
    response.cookies.set(name, "", {
      httpOnly: true,
      secure: process.env.NODE_ENV === "production",
      sameSite: "lax",
      path: "/",
      maxAge: 0,
    });
  }
  return response;
}

export async function POST() {
  const refreshToken = (await cookies()).get(REFRESH_COOKIE)?.value;
  if (!refreshToken) {
    return clearAuth(NextResponse.json({ message: "Refresh session unavailable." }, { status: 401 }));
  }

  try {
    const upstream = await fetch(`${apiBaseUrl()}/api/v1/auth/refresh`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ refresh_token: refreshToken }),
      cache: "no-store",
    });
    const correlationId = upstream.headers.get("x-correlation-id");
    const passthrough = correlationId ? { "X-Correlation-ID": correlationId } : undefined;
    if (upstream.status === 401) {
      return clearAuth(NextResponse.json({ message: "Session expired. Sign in again." }, { status: 401, headers: passthrough }));
    }
    if (!upstream.ok) {
      return NextResponse.json({ message: "Session refresh is temporarily unavailable." }, { status: 502, headers: passthrough });
    }

    const token = (await upstream.json()) as TokenResponse;
    if (!token.access_token || !token.refresh_token) {
      return clearAuth(NextResponse.json({ message: "Invalid refreshed session." }, { status: 502 }));
    }
    const response = NextResponse.json({ refreshed: true });
    const cookieOptions = {
      httpOnly: true,
      secure: process.env.NODE_ENV === "production",
      sameSite: "lax" as const,
      path: "/",
    };
    response.cookies.set(SESSION_COOKIE, token.access_token, { ...cookieOptions, maxAge: token.expires_in });
    response.cookies.set(REFRESH_COOKIE, token.refresh_token, {
      ...cookieOptions,
      maxAge: token.refresh_expires_in,
    });
    return response;
  } catch {
    return NextResponse.json({ message: "Unable to reach the identity service." }, { status: 502 });
  }
}
