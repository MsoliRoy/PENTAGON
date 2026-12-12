import { NextResponse } from "next/server";

import { apiBaseUrl, getSessionToken } from "@/lib/server-api";

interface RouteContext {
  params: Promise<{ organisationId: string }>;
}

export async function GET(_request: Request, context: RouteContext) {
  const token = await getSessionToken();
  if (!token) return NextResponse.json({ message: "Authentication required." }, { status: 401 });

  const { organisationId } = await context.params;
  if (!/^[0-9a-f-]{36}$/i.test(organisationId)) {
    return NextResponse.json({ message: "Invalid organisation identifier." }, { status: 400 });
  }

  try {
    const upstream = await fetch(
      `${apiBaseUrl()}/api/v1/organisations/${organisationId}/workspaces`,
      {
        headers: { Authorization: `Bearer ${token}` },
        cache: "no-store",
      },
    );
    const body = await upstream.json();
    return NextResponse.json(body, { status: upstream.status });
  } catch {
    return NextResponse.json({ message: "Workspace service is unavailable." }, { status: 502 });
  }
}
