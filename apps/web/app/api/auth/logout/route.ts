import { NextResponse } from "next/server";

import { SESSION_COOKIE } from "@/lib/server-api";

export async function POST() {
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
