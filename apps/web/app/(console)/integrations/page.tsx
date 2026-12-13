import { IntegrationRegistry } from "@/components/integration-registry";

export const metadata = { title: "Integrations" };

export default function IntegrationsPage() {
  return (
    <div className="page-stack">
      <div className="page-heading">
        <div>
          <div className="eyebrow">ECOSYSTEM / CONNECTIVITY</div>
          <h1>Group integrations</h1>
          <p>Coordinate the Group’s systems while each product retains its own data, permissions and authority.</p>
        </div>
        <span className="status-badge status-warning">Governed connectivity</span>
      </div>
      <IntegrationRegistry />
    </div>
  );
}
