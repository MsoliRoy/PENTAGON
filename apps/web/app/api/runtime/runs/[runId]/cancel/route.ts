import { NextResponse } from "next/server";

import { proxyWorkspaceApi } from "@/lib/workspace-api";

interface RouteContext {
  params: Promise<{ runId: string }>;
}

export async function POST(request: Request, context: RouteContext) {
  const { runId } = await context.params;
  if (!/^[0-9a-f-]{36}$/i.test(runId)) {
    return NextResponse.json({ detail: "Invalid run identifier." }, { status: 400 });
  }
  return proxyWorkspaceApi(request, "runtime/runs/" + encodeURIComponent(runId) + "/cancel");
}
