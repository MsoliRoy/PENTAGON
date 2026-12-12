import { cookies } from "next/headers";
import { NextResponse } from "next/server";

import { apiBaseUrl, SESSION_COOKIE } from "@/lib/server-api";

const REFRESH_COOKIE = "pentagon_refresh";

export async function POST() {
  const cookieStore = await cookies();
  const token = cookieStore.get(SESSION_COOKIE)?.value;

  if (token) {
    try {
      await fetch(`${apiBaseUrl()}/api/v1/auth/logout`, {
        method: "POST",
        headers: { Authorization: `Bearer ${token}` },
        cache: "no-store",
      });
    } catch {
      // Clear local cookies even if the identity service is unavailable.
    }
  }

  const response = NextResponse.json({ authenticated: false });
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
