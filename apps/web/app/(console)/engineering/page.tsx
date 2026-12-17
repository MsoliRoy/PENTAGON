import { EngineeringIntelligence } from "@/components/engineering-intelligence";
import { getWorkspaceApiData } from "@/lib/server-api";
import type { EngineeringMetrics } from "@/lib/engineering-types";

export const metadata = { title: "Engineering Intelligence" };

export default async function EngineeringPage() {
  const metrics = await getWorkspaceApiData<EngineeringMetrics>("engineering/metrics?days=30");
  return <EngineeringIntelligence initialMetrics={metrics} />;
}