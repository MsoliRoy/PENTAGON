import { NextResponse } from "next/server";

import { proxyWorkspaceApi } from "@/lib/workspace-api";

type RouteContext = { params: Promise<{ segments: string[] }> };

export async function GET(request: Request, context: RouteContext) {
  const { segments } = await context.params;
  const validStatus = segments.length === 1 && segments[0] === "status";
  const validEvidence =
    segments.length === 3 &&
    (segments[2] === "pull-requests" || segments[2] === "workflow-runs");

  if (!validStatus && !validEvidence) {
    return NextResponse.json({ detail: "Not found." }, { status: 404 });
  }

  const path = segments.map((segment) => encodeURIComponent(segment)).join("/");
  return proxyWorkspaceApi(request, `integrations/github/${path}`);
}
