import type { JobStatus } from "../api/client";
import { PIPELINE_STEPS, stepIndex } from "../utils/jobUtils";

interface PipelineProgressProps {
  status: JobStatus;
}

export default function PipelineProgress({ status }: PipelineProgressProps) {
  const current = stepIndex(status);
  const failed = status === "failed";
  const cancelled = status === "cancelled";

  return (
    <div className="pipeline" role="progressbar" aria-valuenow={current} aria-valuemax={4}>
      {PIPELINE_STEPS.map((step, idx) => {
        const done = !failed && !cancelled && current > idx;
        const active = !failed && !cancelled && current === idx;
        const error = failed && idx === Math.min(current, 3);

        return (
          <div
            key={step.label}
            className={`pipeline-step ${done ? "done" : ""} ${active ? "active" : ""} ${error ? "error" : ""}`}
          >
            <div className="pipeline-dot">
              {done ? (
                <svg width="12" height="12" viewBox="0 0 12 12" fill="none" aria-hidden>
                  <path d="M2 6l3 3 5-5" stroke="currentColor" strokeWidth="2" strokeLinecap="round" />
                </svg>
              ) : (
                <span>{idx + 1}</span>
              )}
            </div>
            <span className="pipeline-label">{step.label}</span>
          </div>
        );
      })}
    </div>
  );
}
