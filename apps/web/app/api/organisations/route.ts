import { NextResponse } from "next/server";

import { apiBaseUrl, getSessionToken } from "@/lib/server-api";

export async function GET() {
  const token = await getSessionToken();
  if (!token) return NextResponse.json({ message: "Authentication required." }, { status: 401 });

  try {
    const upstream = await fetch(`${apiBaseUrl()}/api/v1/organisations`, {
      headers: { Authorization: `Bearer ${token}` },
      cache: "no-store",
    });
    const body = await upstream.json();
    return NextResponse.json(body, { status: upstream.status });
  } catch {
    return NextResponse.json({ message: "Organisation service is unavailable." }, { status: 502 });
  }
}
