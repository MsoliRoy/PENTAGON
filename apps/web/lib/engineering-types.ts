export interface EngineeringMetrics {
  generated_at: string;
  window_days: number;
  runs: {
    total: number;
    awaiting_approval: number;
    queued: number;
    claimed: number;
    running: number;
    succeeded: number;
    failed: number;
    cancelled: number;
    terminal: number;
    success_rate_pct: number | null;
    average_duration_ms: number | null;
  };
  usage: {
    events: number;
    prompt_tokens: number;
    completion_tokens: number;
    total_tokens: number;
    average_latency_ms: number | null;
    telemetry_coverage_pct: number | null;
    sources: Record<string, number>;
    by_provider_model: {
      provider: string;
      model: string;
      events: number;
      prompt_tokens: number;
      completion_tokens: number;
      total_tokens: number;
      average_latency_ms: number | null;
    }[];
    daily: {
      day: string;
      events: number;
      prompt_tokens: number;
      completion_tokens: number;
      total_tokens: number;
    }[];
    monetary_cost_status: string;
    monetary_cost_authority: string;
  };
  tasks: {
    total: number;
    planned: number;
    queued: number;
    in_progress: number;
    blocked: number;
    completed: number;
    cancelled: number;
    overdue: number;
    completed_in_window: number;
  };
  agents_registered: number;
  agents_active: number;
  agents: {
    agent_id: string;
    name: string;
    status: string;
    runs: number;
    succeeded: number;
    failed: number;
    total_tokens: number;
    average_latency_ms: number | null;
    success_rate_pct: number | null;
  }[];
  budget: {
    enabled: boolean;
    monthly_limit_tokens: number;
    period_start: string;
    reserved_tokens: number;
    consumed_tokens: number;
    remaining_tokens: number;
  };
}