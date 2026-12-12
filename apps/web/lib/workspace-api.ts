import { cookies } from "next/headers";
import { NextResponse } from "next/server";

import { apiBaseUrl, getSessionToken } from "@/lib/server-api";

const ORG_COOKIE = "pentagon_organisation";
const WORKSPACE_COOKIE = "pentagon_workspace";

export async function proxyWorkspaceApi(request: Request, apiPath: string): Promise<NextResponse> {
  const token = await getSessionToken();
  if (!token) {
    return NextResponse.json({ detail: "Authentication required." }, { status: 401 });
  }

  const cookieStore = await cookies();
  const organisationId = cookieStore.get(ORG_COOKIE)?.value;
  const workspaceId = cookieStore.get(WORKSPACE_COOKIE)?.value;
  if (
    !organisationId || !/^[0-9a-f-]{36}$/i.test(organisationId) ||
    !workspaceId || !/^[0-9a-f-]{36}$/i.test(workspaceId)
  ) {
    return NextResponse.json({ detail: "Select an authorised workspace first." }, { status: 409 });
  }

  const incomingUrl = new URL(request.url);
  const target = new URL(`/api/v1/${apiPath.replace(/^\/+/, "")}${incomingUrl.search}`, apiBaseUrl());
  const method = request.method.toUpperCase();
  let body: string | undefined;
  if (method !== "GET" && method !== "HEAD") {
    body = await request.text();
  }

  try {
    const upstream = await fetch(target, {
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
    const responseBody = await upstream.text();
    return new NextResponse(responseBody, {
      status: upstream.status,
      headers: {
        "Content-Type": upstream.headers.get("content-type") ?? "application/json",
        "Cache-Control": "no-store",
      },
    });
  } catch {
    return NextResponse.json({ detail: "The workspace API is unavailable." }, { status: 502 });
  }
}
