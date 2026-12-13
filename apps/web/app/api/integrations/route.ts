import { proxyWorkspaceApi } from "@/lib/workspace-api";

export async function GET(request: Request) {
  return proxyWorkspaceApi(request, "integrations");
}

export async function POST(request: Request) {
  return proxyWorkspaceApi(request, "integrations");
}
