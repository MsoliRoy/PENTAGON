import { proxyWorkspaceApi } from "@/lib/workspace-api";

export async function GET(request: Request) {
  return proxyWorkspaceApi(request, "runtime/budget");
}

export async function PUT(request: Request) {
  return proxyWorkspaceApi(request, "runtime/budget");
}
