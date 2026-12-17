import { IntegrationRegistry } from "@/components/integration-registry";
import { ProviderEvidencePanel } from "@/components/provider-evidence-panel";

export const metadata = { title: "Integrations" };

export default function IntegrationsPage() {
  return (
    <div className="page-stack">
      <div className="page-heading">
        <div>
          <div className="eyebrow">ECOSYSTEM / CONNECTIVITY</div>
          <h1>Integrations</h1>
          <p>Register approved system boundaries, scoped service identities and secret-manager references.</p>
        </div>
        <span className="status-badge status-warning">Registry baseline</span>
      </div>
      <ProviderEvidencePanel />
      <IntegrationRegistry />
    </div>
  );
}
