import { redirect } from "next/navigation";

import { ConsoleShell } from "@/components/console-shell";
import { getActiveWorkspaceContext, getServerSession } from "@/lib/server-api";

export default async function ConsoleLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  const session = await getServerSession();
  if (!session) redirect("/login");
  const context = await getActiveWorkspaceContext();

  return (
    <ConsoleShell initialSession={session} initialContext={context}>
      {children}
    </ConsoleShell>
  );
}
