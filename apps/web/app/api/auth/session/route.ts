import { NextResponse } from "next/server";

import { getServerSession } from "@/lib/server-api";

export async function GET() {
  const session = await getServerSession();
  if (!session) {
    return NextResponse.json({ message: "Authentication required." }, { status: 401 });
  }
  return NextResponse.json(session);
}
