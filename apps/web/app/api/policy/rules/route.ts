import { proxyWorkspaceApi } from "@/lib/workspace-api";

export async function GET(request: Request) {
  return proxyWorkspaceApi(request, "policy/rules");
}

export async function POST(request: Request) {
  return proxyWorkspaceApi(request, "policy/rules");
}
