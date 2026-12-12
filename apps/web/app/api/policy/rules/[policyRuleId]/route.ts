import { NextResponse } from "next/server";

import { proxyWorkspaceApi } from "@/lib/workspace-api";

interface RouteContext {
  params: Promise<{ policyRuleId: string }>;
}

export async function PATCH(request: Request, context: RouteContext) {
  const { policyRuleId } = await context.params;
  if (!/^[0-9a-f-]{36}$/i.test(policyRuleId)) {
    return NextResponse.json({ detail: "Invalid policy rule identifier." }, { status: 400 });
  }
  return proxyWorkspaceApi(request, `policy/rules/${encodeURIComponent(policyRuleId)}`);
}
