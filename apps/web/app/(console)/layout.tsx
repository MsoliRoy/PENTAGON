import { redirect } from "next/navigation";

import { ConsoleShell } from "@/components/console-shell";
import { getServerSession } from "@/lib/server-api";

export default async function ConsoleLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  const session = await getServerSession();
  if (!session) redirect("/login");

  return (
    <ConsoleShell initialSession={session}>
      {children}
    </ConsoleShell>
  );
}
