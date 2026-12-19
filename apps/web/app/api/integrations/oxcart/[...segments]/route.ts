import { NextResponse } from "next/server";

import { proxyWorkspaceApi } from "@/lib/workspace-api";

type RouteContext = { params: Promise<{ segments: string[] }> };

export async function GET(request: Request, context: RouteContext) {
  const { segments } = await context.params;
  const allowed = segments.length === 1 && ["status", "evidence"].includes(segments[0]);

  if (!allowed) {
    return NextResponse.json({ detail: "Not found." }, { status: 404 });
  }

  return proxyWorkspaceApi(
    request,
    `integrations/oxcart/${encodeURIComponent(segments[0])}`,
  );
}
