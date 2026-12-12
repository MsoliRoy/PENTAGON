import { cookies } from "next/headers";
import { NextResponse } from "next/server";

import { apiBaseUrl, SESSION_COOKIE } from "@/lib/server-api";

export async function POST() {
  const cookieStore = await cookies();
  const token = cookieStore.get(SESSION_COOKIE)?.value;

  if (token) {
    try {
      await fetch(apiBaseUrl() + "/api/v1/auth/logout", {
        method: "POST",
        headers: { Authorization: "Bearer " + token },
        cache: "no-store",
      });
    } catch {
      // Clear the local cookie even when the API is temporarily unavailable.
      // The short-lived JWT remains bounded by its original expiry in that case.
    }
  }

  const response = NextResponse.json({ authenticated: false });
  for (const name of [SESSION_COOKIE, "pentagon_organisation", "pentagon_workspace"]) {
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
