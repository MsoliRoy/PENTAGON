import { cookies } from "next/headers";
import { NextRequest, NextResponse } from "next/server";

import { apiBaseUrl, getSessionToken } from "@/lib/server-api";
import type { ActiveContext } from "@/lib/types";

const ORG_COOKIE = "pentagon_organisation";
const WORKSPACE_COOKIE = "pentagon_workspace";

function cookieOptions(maxAge: number) {
  return {
    httpOnly: true,
    secure: process.env.NODE_ENV === "production",
    sameSite: "lax" as const,
    path: "/",
    maxAge,
  };
}

export async function GET() {
  const token = await getSessionToken();
  const cookieStore = await cookies();
  const organisationId = cookieStore.get(ORG_COOKIE)?.value;
  const workspaceId = cookieStore.get(WORKSPACE_COOKIE)?.value;

  if (!token || !organisationId || !workspaceId) {
    return NextResponse.json({ context: null, organisation_id: organisationId ?? null, workspace_id: workspaceId ?? null });
  }

  try {
    const upstream = await fetch(`${apiBaseUrl()}/api/v1/context`, {
      headers: {
        Authorization: `Bearer ${token}`,
        "X-Organisation-ID": organisationId,
        "X-Workspace-ID": workspaceId,
      },
      cache: "no-store",
    });

    if (!upstream.ok) {
      const response = NextResponse.json({ context: null, organisation_id: null, workspace_id: null });
      response.cookies.set(ORG_COOKIE, "", cookieOptions(0));
      response.cookies.set(WORKSPACE_COOKIE, "", cookieOptions(0));
      return response;
    }

    const context = (await upstream.json()) as ActiveContext;
    return NextResponse.json({ context, organisation_id: organisationId, workspace_id: workspaceId });
  } catch {
    return NextResponse.json({ message: "Unable to verify the selected workspace." }, { status: 502 });
  }
}

export async function POST(request: NextRequest) {
  const token = await getSessionToken();
  if (!token) return NextResponse.json({ message: "Authentication required." }, { status: 401 });

  let body: { organisation_id?: string; workspace_id?: string };
  try {
    body = (await request.json()) as { organisation_id?: string; workspace_id?: string };
  } catch {
    return NextResponse.json({ message: "A valid workspace selection is required." }, { status: 400 });
  }

  const organisationId = body.organisation_id;
  const workspaceId = body.workspace_id;
  if (
    !organisationId || !/^[0-9a-f-]{36}$/i.test(organisationId) ||
    !workspaceId || !/^[0-9a-f-]{36}$/i.test(workspaceId)
  ) {
    return NextResponse.json({ message: "Invalid organisation or workspace identifier." }, { status: 400 });
  }

  try {
    const upstream = await fetch(`${apiBaseUrl()}/api/v1/context`, {
      headers: {
        Authorization: `Bearer ${token}`,
        "X-Organisation-ID": organisationId,
        "X-Workspace-ID": workspaceId,
      },
      cache: "no-store",
    });

    const responseBody = await upstream.json();
    if (!upstream.ok) {
      return NextResponse.json(
        { message: responseBody.detail ?? "This workspace is not available to your account." },
        { status: upstream.status },
      );
    }

    const response = NextResponse.json({ context: responseBody });
    response.cookies.set(ORG_COOKIE, organisationId, cookieOptions(60 * 60 * 12));
    response.cookies.set(WORKSPACE_COOKIE, workspaceId, cookieOptions(60 * 60 * 12));
    return response;
  } catch {
    return NextResponse.json({ message: "Unable to verify the selected workspace." }, { status: 502 });
  }
}

export async function DELETE() {
  const response = NextResponse.json({ context: null });
  response.cookies.set(ORG_COOKIE, "", cookieOptions(0));
  response.cookies.set(WORKSPACE_COOKIE, "", cookieOptions(0));
  return response;
}
