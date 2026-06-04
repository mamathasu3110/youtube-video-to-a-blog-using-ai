import type { Job } from "../api/client";
import { isActiveJob } from "../api/client";
import StatusBadge from "./StatusBadge";
import { formatRelativeTime } from "../utils/jobUtils";

interface JobListProps {
  jobs: Job[];
  selectedId: string | null;
  onSelect: (job: Job) => void;
  onCancel: (job: Job) => void;
}

export default function JobList({ jobs, selectedId, onSelect, onCancel }: JobListProps) {
  if (jobs.length === 0) {
    return (
      <div className="empty-sidebar">
        <p className="empty-title">No conversions yet</p>
        <p className="empty-hint">Paste a YouTube URL above and click Convert.</p>
      </div>
    );
  }

  const newestId = jobs[0]?.id;

  return (
    <ul className="job-list">
      {jobs.map((job) => (
        <li key={job.id}>
          <button
            type="button"
            className={`job-item ${selectedId === job.id ? "active" : ""}`}
            onClick={() => onSelect(job)}
          >
            {job.id === newestId && job.status === "completed" && (
              <span className="job-new-tag">New</span>
            )}
            <div className="job-item-top">
              <StatusBadge status={job.status} pulse={isActiveJob(job.status)} />
              <span className="job-time">{formatRelativeTime(job.created_at)}</span>
            </div>
            <p className="job-item-title">{job.video_title || job.video_id}</p>
            {isActiveJob(job.status) && (
              <span
                className="job-cancel-link"
                onClick={(e) => {
                  e.stopPropagation();
                  onCancel(job);
                }}
                role="button"
                tabIndex={0}
                onKeyDown={(e) => e.key === "Enter" && onCancel(job)}
              >
                Cancel
              </span>
            )}
          </button>
        </li>
      ))}
    </ul>
  );
}
