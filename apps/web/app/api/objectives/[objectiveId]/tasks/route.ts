import { NextResponse } from "next/server";

import { proxyWorkspaceApi } from "@/lib/workspace-api";

interface RouteContext {
  params: Promise<{ objectiveId: string }>;
}

export async function GET(request: Request, context: RouteContext) {
  const { objectiveId } = await context.params;
  if (!/^[0-9a-f-]{36}$/i.test(objectiveId)) {
    return NextResponse.json({ detail: "Invalid objective identifier." }, { status: 400 });
  }
  return proxyWorkspaceApi(request, `objectives/${encodeURIComponent(objectiveId)}/tasks`);
}

export async function POST(request: Request, context: RouteContext) {
  const { objectiveId } = await context.params;
  if (!/^[0-9a-f-]{36}$/i.test(objectiveId)) {
    return NextResponse.json({ detail: "Invalid objective identifier." }, { status: 400 });
  }
  return proxyWorkspaceApi(request, `objectives/${encodeURIComponent(objectiveId)}/tasks`);
}
