import { NextResponse } from "next/server";

import { proxyWorkspaceApi } from "@/lib/workspace-api";

interface RouteContext {
  params: Promise<{ approvalId: string }>;
}

export async function POST(request: Request, context: RouteContext) {
  const { approvalId } = await context.params;
  if (!/^[0-9a-f-]{36}$/i.test(approvalId)) {
    return NextResponse.json({ detail: "Invalid approval identifier." }, { status: 400 });
  }
  return proxyWorkspaceApi(request, `approvals/${encodeURIComponent(approvalId)}/decisions`);
}
