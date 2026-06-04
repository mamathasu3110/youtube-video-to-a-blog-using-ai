import { useCallback, useEffect, useState } from "react";
import {
  cancelAllJobs,
  cancelJob,
  checkHealth,
  clearAllJobs,
  createJob,
  getJob,
  isActiveJob,
  listJobs,
  type HealthResponse,
  type Job,
} from "./api/client";
import HealthPill from "./components/HealthPill";
import JobDetail from "./components/JobDetail";
import JobList from "./components/JobList";

const POLL_MS = 3000;

export default function App() {
  const [jobs, setJobs] = useState<Job[]>([]);
  const [selected, setSelected] = useState<Job | null>(null);
  const [url, setUrl] = useState("");
  const [loading, setLoading] = useState(false);
  const [bulkLoading, setBulkLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [healthLoading, setHealthLoading] = useState(true);
  const [polling, setPolling] = useState(false);

  const refreshJobs = useCallback(async () => {
    const data = await listJobs();
    setJobs(data.jobs);
    return data.jobs;
  }, []);

  const refreshSelected = useCallback(async (jobId: string) => {
    const job = await getJob(jobId);
    setSelected(job);
    setJobs((prev) => prev.map((j) => (j.id === job.id ? job : j)));
    return job;
  }, []);

  const loadHealth = useCallback(async () => {
    setHealthLoading(true);
    try {
      const h = await checkHealth();
      setHealth(h);
    } catch {
      setHealth(null);
    } finally {
      setHealthLoading(false);
    }
  }, []);

  useEffect(() => {
    refreshJobs().catch((e) => setError(String(e)));
    loadHealth();
    const onFocus = () => loadHealth();
    window.addEventListener("focus", onFocus);
    return () => window.removeEventListener("focus", onFocus);
  }, [refreshJobs, loadHealth]);

  useEffect(() => {
    if (!selected || !isActiveJob(selected.status)) {
      setPolling(false);
      return;
    }
    setPolling(true);
    const id = setInterval(async () => {
      try {
        const updated = await refreshSelected(selected.id);
        if (!isActiveJob(updated.status)) {
          await refreshJobs();
        }
      } catch {
        /* ignore transient poll errors */
      }
    }, POLL_MS);
    return () => clearInterval(id);
  }, [selected?.id, selected?.status, refreshSelected, refreshJobs]);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    const trimmed = url.trim();
    if (!trimmed) {
      setError("Enter a YouTube URL");
      return;
    }
    setLoading(true);
    try {
      const job = await createJob(trimmed);
      setUrl("");
      await refreshJobs();
      setSelected(job);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to create job");
    } finally {
      setLoading(false);
    }
  }

  function handlePaste() {
    navigator.clipboard.readText().then((text) => {
      const match = text.match(/(?:youtube\.com\/watch\?v=|youtu\.be\/)([a-zA-Z0-9_-]{11})/);
      if (match) setUrl(match[0].startsWith("http") ? text.trim() : `https://www.youtube.com/watch?v=${match[1]}`);
      else if (text.includes("youtube") || text.includes("youtu.be")) setUrl(text.trim());
    }).catch(() => {});
  }

  async function handleCancelJob(job: Job) {
    setError(null);
    try {
      const updated = await cancelJob(job.id);
      setSelected(updated);
      await refreshJobs();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to cancel job");
    }
  }

  async function handleCancelAll() {
    setBulkLoading(true);
    setError(null);
    try {
      await cancelAllJobs();
      if (selected && isActiveJob(selected.status)) {
        await refreshSelected(selected.id);
      }
      await refreshJobs();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to cancel jobs");
    } finally {
      setBulkLoading(false);
    }
  }

  async function handleClearAll() {
    if (!confirm("Clear all jobs from history? Running jobs will be cancelled first.")) {
      return;
    }
    setBulkLoading(true);
    setError(null);
    try {
      await clearAllJobs();
      setSelected(null);
      await refreshJobs();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to clear jobs");
    } finally {
      setBulkLoading(false);
    }
  }

  const hasActive = jobs.some((j) => isActiveJob(j.status));
  const completedCount = jobs.filter((j) => j.status === "completed").length;

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="sidebar-brand">
          <h1>YouTube → Blog</h1>
          <p className="brand-tagline">AI-powered caption-to-blog pipeline</p>
        </div>

        <section className="panel-convert">
          <h2 className="panel-title">New conversion</h2>
          <form onSubmit={handleSubmit}>
            <label className="sr-only" htmlFor="youtube-url">YouTube URL</label>
            <div className="url-field">
              <div className="url-field-row">
                <input
                  id="youtube-url"
                  type="url"
                  placeholder="Paste YouTube URL…"
                  value={url}
                  onChange={(e) => setUrl(e.target.value)}
                  disabled={loading || bulkLoading}
                  autoComplete="off"
                />
                <button
                  type="button"
                  className="btn-icon"
                  title="Paste from clipboard"
                  onClick={handlePaste}
                  disabled={loading || bulkLoading}
                >
                  Paste
                </button>
              </div>
              <button
                type="submit"
                className="btn btn-primary btn-block"
                disabled={loading || bulkLoading || !url.trim()}
              >
                {loading ? (
                  <>
                    <span className="spinner" /> Starting…
                  </>
                ) : (
                  "Convert to Blog"
                )}
              </button>
            </div>
          </form>

          <div className="sidebar-actions">
            <button
              type="button"
              className="btn btn-ghost btn-sm"
              disabled={!hasActive || bulkLoading}
              onClick={handleCancelAll}
            >
              Stop all
            </button>
            <button
              type="button"
              className="btn btn-danger-text btn-sm"
              disabled={jobs.length === 0 || bulkLoading}
              onClick={handleClearAll}
            >
              Clear history
            </button>
          </div>
        </section>

        <section className="panel-history">
          <div className="panel-history-head">
            <h2 className="panel-title">History</h2>
            <span className="history-count">{jobs.length}</span>
          </div>
          <JobList
            jobs={jobs}
            selectedId={selected?.id ?? null}
            onSelect={(j) => {
              setSelected(j);
              refreshSelected(j.id).catch(() => setSelected(j));
            }}
            onCancel={handleCancelJob}
          />
        </section>

        <div className="sidebar-health">
          <HealthPill health={health} loading={healthLoading} />
        </div>
      </aside>

      <div className="main-area">
        <div className="main-topbar">
          {jobs.length > 0 && (
            <span className="job-count">{completedCount} of {jobs.length} completed</span>
          )}
        </div>

        {error && (
          <div className="alert alert-error alert-dismiss">
            <div>
              <strong>Error</strong>
              <p>{error}</p>
            </div>
            <button type="button" className="alert-close" onClick={() => setError(null)} aria-label="Dismiss">
              ×
            </button>
          </div>
        )}

        <main className="main-panel">
          <JobDetail job={selected} polling={polling} onCancel={handleCancelJob} />
        </main>
      </div>
    </div>
  );
}
