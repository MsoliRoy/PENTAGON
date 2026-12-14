import { proxyWorkspaceApi } from "@/lib/workspace-api";

export async function GET(request: Request) {
  return proxyWorkspaceApi(request, "approvals");
}

export async function POST(request: Request) {
  return proxyWorkspaceApi(request, "approvals");
}
