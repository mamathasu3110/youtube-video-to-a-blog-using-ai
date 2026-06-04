/** API client for YouTube-to-blog backend. */

export type JobStatus =
  | "pending"
  | "fetching"
  | "transcribing"
  | "generating"
  | "completed"
  | "failed"
  | "cancelled";

export interface BlogArtifacts {
  title: string;
  meta_description: string;
  transcript: string;
  description: string;
  content: string;
  conclusion: string;
  markdown: string;
}

export interface Job {
  id: string;
  youtube_url: string;
  video_id: string;
  status: JobStatus;
  error_message?: string | null;
  video_title?: string | null;
  artifacts?: BlogArtifacts | null;
  created_at: string;
  updated_at: string;
}

const API_BASE = "/api";

function formatErrorDetail(detail: unknown): string {
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) {
    return detail.map((d) => (typeof d === "object" && d && "msg" in d ? String((d as { msg: string }).msg) : String(d))).join("; ");
  }
  if (detail && typeof detail === "object") return JSON.stringify(detail);
  return "Request failed";
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    headers: { "Content-Type": "application/json", ...init?.headers },
    ...init,
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(formatErrorDetail(err.detail) || `Request failed: ${res.status}`);
  }
  if (res.status === 204) return undefined as T;
  return res.json();
}

export interface HealthResponse {
  status: string;
  llm_provider?: string;
  llm_model_fast?: string;
  llm_model_write?: string;
  detail?: string;
  supported_providers?: string[];
}

export async function checkHealth(): Promise<HealthResponse> {
  return request("/health");
}

export async function createJob(youtubeUrl: string): Promise<Job> {
  return request("/jobs", {
    method: "POST",
    body: JSON.stringify({ youtube_url: youtubeUrl }),
  });
}

export async function listJobs(): Promise<{ jobs: Job[]; total: number }> {
  return request("/jobs");
}

export async function getJob(jobId: string): Promise<Job> {
  return request(`/jobs/${jobId}`);
}

export async function cancelJob(jobId: string): Promise<Job> {
  return request(`/jobs/${jobId}/cancel`, { method: "POST" });
}

export async function cancelAllJobs(): Promise<{ cancelled: number }> {
  return request("/jobs/cancel-all", { method: "POST" });
}

export async function clearAllJobs(): Promise<{ deleted: number; cancelled: number }> {
  return request("/jobs", { method: "DELETE" });
}

export async function deleteJob(jobId: string): Promise<void> {
  await request(`/jobs/${jobId}`, { method: "DELETE" });
}

export const ACTIVE_JOB_STATUSES: JobStatus[] = [
  "pending",
  "fetching",
  "transcribing",
  "generating",
];

export function isActiveJob(status: JobStatus): boolean {
  return ACTIVE_JOB_STATUSES.includes(status);
}
