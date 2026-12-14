import { redirect } from "next/navigation";

import { LoginForm } from "@/app/login/login-form";
import { getServerSession } from "@/lib/server-api";

export default async function LoginPage() {
  const session = await getServerSession();
  if (session) redirect("/overview");

  return (
    <main className="login-screen">
      <section className="login-brand-panel">
        <div className="brand-lockup">
          <div className="brand-mark">P</div>
          <div>
            <div className="brand-name">PENTAGON</div>
            <div className="brand-subtitle">EXECUTIVE INTELLIGENCE</div>
          </div>
        </div>
        <div className="login-manifesto">
          <span className="eyebrow">ROY AI GROUP</span>
          <h1>Clarity at the centre.<br /><em>Control at every edge.</em></h1>
          <p>A governed command environment for executive priorities, specialist intelligence and institutional execution.</p>
          <div className="login-principles">
            <span><i /> Private by design</span>
            <span><i /> Permission-led execution</span>
            <span><i /> Human authority retained</span>
          </div>
        </div>
        <div className="login-footer">PRIVATE EXECUTIVE ENVIRONMENT <span>•</span> GROUP HEADQUARTERS</div>
      </section>
      <section className="login-form-panel">
        <LoginForm />
        <div className="login-legal">Authorised access only. All activity is subject to workspace permissions and audit controls.</div>
      </section>
    </main>
  );
}
