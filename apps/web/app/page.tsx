import { redirect } from "next/navigation";

import { getServerSession } from "@/lib/server-api";

export default async function HomePage() {
  const session = await getServerSession();
  redirect(session ? "/overview" : "/login");
}
