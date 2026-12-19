import { NextResponse } from "next/server";

import { proxyWorkspaceApi } from "@/lib/workspace-api";

interface RouteContext {
  params: Promise<{ scenarioId: string }>;
}

export async function GET(request: Request, context: RouteContext) {
  const { scenarioId } = await context.params;
  if (!/^[0-9a-f-]{36}$/i.test(scenarioId)) {
    return NextResponse.json({ detail: "Invalid scenario identifier." }, { status: 400 });
  }
  return proxyWorkspaceApi(request, `foresight/scenarios/${encodeURIComponent(scenarioId)}/versions`);
}

export async function POST(request: Request, context: RouteContext) {
  const { scenarioId } = await context.params;
  if (!/^[0-9a-f-]{36}$/i.test(scenarioId)) {
    return NextResponse.json({ detail: "Invalid scenario identifier." }, { status: 400 });
  }
  return proxyWorkspaceApi(request, `foresight/scenarios/${encodeURIComponent(scenarioId)}/versions`);
}
