import type { JobStatus } from "../api/client";

const LABELS: Record<JobStatus, string> = {
  pending: "Queued",
  fetching: "Fetching",
  transcribing: "Transcript",
  generating: "Writing",
  completed: "Done",
  failed: "Failed",
  cancelled: "Cancelled",
};

interface StatusBadgeProps {
  status: JobStatus;
  pulse?: boolean;
}

export default function StatusBadge({ status, pulse }: StatusBadgeProps) {
  return (
    <span className={`status-badge status-${status} ${pulse ? "pulse" : ""}`}>
      {LABELS[status]}
    </span>
  );
}
