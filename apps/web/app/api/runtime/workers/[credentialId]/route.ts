import { NextResponse } from "next/server";

import { proxyWorkspaceApi } from "@/lib/workspace-api";

interface RouteContext {
  params: Promise<{ credentialId: string }>;
}

export async function PATCH(request: Request, context: RouteContext) {
  const { credentialId } = await context.params;
  if (!/^[0-9a-f-]{36}$/i.test(credentialId)) {
    return NextResponse.json({ detail: "Invalid credential identifier." }, { status: 400 });
  }
  return proxyWorkspaceApi(request, "runtime/workers/" + encodeURIComponent(credentialId));
}
