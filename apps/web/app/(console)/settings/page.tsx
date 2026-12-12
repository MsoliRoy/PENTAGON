import { Icon } from "@/components/icon";
import { getServerSession } from "@/lib/server-api";

export const metadata = { title: "Settings" };

export default async function SettingsPage() {
  const session = await getServerSession();
  return (
    <div className="page-stack">
      <div className="page-heading">
        <div>
          <span className="eyebrow">ECOSYSTEM / PREFERENCES</span>
          <h1>Workspace settings</h1>
          <p>Account identity and the security boundaries governing this command environment.</p>
        </div>
        <span className="status-badge status-success">Authenticated</span>
      </div>

      <section className="surface-card settings-section">
        <div className="surface-card-heading">
          <div><span className="eyebrow">IDENTITY</span><h2>Account profile</h2></div>
          <div className="settings-icon"><Icon name="users" /></div>
        </div>
        <div className="settings-details">
          <div><span>Display name</span><strong>{session?.user.display_name ?? "—"}</strong></div>
          <div><span>Email address</span><strong>{session?.user.email ?? "—"}</strong></div>
          <div><span>Account identifier</span><strong className="monospace">{session?.user.id ?? "—"}</strong></div>
        </div>
      </section>

      <section className="surface-card settings-section">
        <div className="surface-card-heading">
          <div><span className="eyebrow">SECURITY POSTURE</span><h2>Session and access</h2></div>
          <div className="settings-icon"><Icon name="shield-check" /></div>
        </div>
        <div className="security-setting">
          <div><strong>Server-managed authentication</strong><span>Access tokens are held in HTTP-only cookies and are not exposed to client-side JavaScript.</span></div>
          <span className="status-badge status-success">Enabled</span>
        </div>
        <div className="security-setting">
          <div><strong>Membership-verified workspace access</strong><span>Organisation and workspace selection is checked by the identity API.</span></div>
          <span className="status-badge status-success">Enabled</span>
        </div>
        <div className="security-setting">
          <div><strong>Multi-factor authentication</strong><span>Not yet available in the current identity service.</span></div>
          <span className="status-badge status-warning">Pending</span>
        </div>
      </section>
    </div>
  );
}
