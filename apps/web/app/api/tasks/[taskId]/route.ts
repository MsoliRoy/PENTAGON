import { NextResponse } from "next/server";

import { proxyWorkspaceApi } from "@/lib/workspace-api";

interface RouteContext {
  params: Promise<{ taskId: string }>;
}

export async function PATCH(request: Request, context: RouteContext) {
  const { taskId } = await context.params;
  if (!/^[0-9a-f-]{36}$/i.test(taskId)) {
    return NextResponse.json({ detail: "Invalid task identifier." }, { status: 400 });
  }
  return proxyWorkspaceApi(request, `tasks/${encodeURIComponent(taskId)}`);
}
