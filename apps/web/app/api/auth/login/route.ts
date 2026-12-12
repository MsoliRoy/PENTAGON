import { NextRequest, NextResponse } from "next/server";

import { apiBaseUrl, SESSION_COOKIE } from "@/lib/server-api";

const REFRESH_COOKIE = "pentagon_refresh";

type TokenResponse = {
  access_token: string;
  expires_in: number;
  refresh_token: string;
  refresh_expires_in: number;
};

export async function POST(request: NextRequest) {
  let payload: { email?: string; password?: string };
  try {
    payload = (await request.json()) as { email?: string; password?: string };
  } catch {
    return NextResponse.json({ message: "A valid email and password are required." }, { status: 400 });
  }

  const email = payload.email?.trim();
  const password = payload.password;
  if (!email || !password || password.length > 1024) {
    return NextResponse.json({ message: "A valid email and password are required." }, { status: 400 });
  }

  try {
    const upstream = await fetch(`${apiBaseUrl()}/api/v1/auth/token`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ email, password }),
      cache: "no-store",
    });

    if (!upstream.ok) {
      return NextResponse.json(
        { message: upstream.status === 401 ? "Email or password is incorrect." : "Authentication is temporarily unavailable." },
        { status: upstream.status === 401 ? 401 : 502 },
      );
    }

    const token = (await upstream.json()) as TokenResponse;
    if (
      !token.access_token ||
      !Number.isFinite(token.expires_in) ||
      !token.refresh_token ||
      !Number.isFinite(token.refresh_expires_in)
    ) {
      return NextResponse.json({ message: "The identity service returned an invalid session." }, { status: 502 });
    }

    const response = NextResponse.json({ authenticated: true });
    const cookieOptions = {
      httpOnly: true,
      secure: process.env.NODE_ENV === "production",
      sameSite: "lax" as const,
      path: "/",
    };
    response.cookies.set(SESSION_COOKIE, token.access_token, {
      ...cookieOptions,
      maxAge: token.expires_in,
    });
    response.cookies.set(REFRESH_COOKIE, token.refresh_token, {
      ...cookieOptions,
      maxAge: token.refresh_expires_in,
    });
    return response;
  } catch {
    return NextResponse.json({ message: "Unable to reach the identity service." }, { status: 502 });
  }
}
