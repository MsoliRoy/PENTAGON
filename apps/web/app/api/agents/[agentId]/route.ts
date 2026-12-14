import { NextResponse } from "next/server";

import { proxyWorkspaceApi } from "@/lib/workspace-api";

interface RouteContext {
  params: Promise<{ agentId: string }>;
}

export async function PATCH(request: Request, context: RouteContext) {
  const { agentId } = await context.params;
  if (!/^[0-9a-f-]{36}$/i.test(agentId)) {
    return NextResponse.json({ detail: "Invalid agent identifier." }, { status: 400 });
  }
  return proxyWorkspaceApi(request, `agents/${encodeURIComponent(agentId)}`);
}
