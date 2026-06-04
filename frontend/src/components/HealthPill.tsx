import type { HealthResponse } from "../api/client";

interface HealthPillProps {
  health: HealthResponse | null;
  loading?: boolean;
}

export default function HealthPill({ health, loading }: HealthPillProps) {
  if (loading) {
    return <span className="health-pill health-loading">Checking API…</span>;
  }
  if (!health) {
    return <span className="health-pill health-offline">Offline</span>;
  }
  if (health.status !== "ok") {
    return (
      <span className="health-pill health-error" title={health.detail}>
        Config error
      </span>
    );
  }
  return (
    <span className="health-pill health-ok" title={`Model: ${health.llm_model_write || health.llm_model_fast}`}>
      <span className="health-dot" />
      {health.llm_provider} · {health.llm_model_fast}
    </span>
  );
}
