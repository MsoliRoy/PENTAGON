import { NextResponse } from "next/server";

import { proxyWorkspaceApi } from "@/lib/workspace-api";

interface RouteContext {
  params: Promise<{ integrationId: string }>;
}

export async function PATCH(request: Request, context: RouteContext) {
  const { integrationId } = await context.params;
  if (!/^[0-9a-f-]{36}$/i.test(integrationId)) {
    return NextResponse.json({ detail: "Invalid integration identifier." }, { status: 400 });
  }
  return proxyWorkspaceApi(request, "integrations/" + encodeURIComponent(integrationId));
}
