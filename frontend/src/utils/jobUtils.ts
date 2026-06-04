import type { JobStatus } from "../api/client";

export const PIPELINE_STEPS: { key: JobStatus | "done"; label: string }[] = [
  { key: "pending", label: "Queued" },
  { key: "fetching", label: "Metadata" },
  { key: "transcribing", label: "Transcript" },
  { key: "generating", label: "Writing" },
  { key: "done", label: "Done" },
];

export function stepIndex(status: JobStatus): number {
  const map: Record<string, number> = {
    pending: 0,
    fetching: 1,
    transcribing: 2,
    generating: 3,
    completed: 4,
    failed: 4,
    cancelled: -1,
  };
  return map[status] ?? 0;
}

export function formatRelativeTime(iso: string): string {
  const diff = Date.now() - new Date(iso).getTime();
  const sec = Math.floor(diff / 1000);
  if (sec < 60) return "just now";
  const min = Math.floor(sec / 60);
  if (min < 60) return `${min}m ago`;
  const hr = Math.floor(min / 60);
  if (hr < 24) return `${hr}h ago`;
  return new Date(iso).toLocaleDateString();
}

export function statusMessage(status: JobStatus): string {
  const messages: Record<JobStatus, string> = {
    pending: "Waiting to start…",
    fetching: "Loading video title and metadata…",
    transcribing: "Downloading captions from YouTube…",
    generating: "AI agents are writing your blog (may take several minutes for long videos)…",
    completed: "Blog post is ready.",
    failed: "Something went wrong.",
    cancelled: "Conversion was cancelled.",
  };
  return messages[status];
}

export function wordCount(text: string): number {
  return text.trim() ? text.trim().split(/\s+/).length : 0;
}
