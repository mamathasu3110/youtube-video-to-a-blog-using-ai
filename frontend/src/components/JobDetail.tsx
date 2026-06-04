import { useEffect, useState } from "react";
import ReactMarkdown from "react-markdown";
import type { Job } from "../api/client";
import { isActiveJob } from "../api/client";
import PipelineProgress from "./PipelineProgress";
import StatusBadge from "./StatusBadge";
import { statusMessage, wordCount } from "../utils/jobUtils";

type Tab = "preview" | "content" | "transcript" | "meta";

interface JobDetailProps {
  job: Job | null;
  polling: boolean;
  onCancel?: (job: Job) => void;
}

export default function JobDetail({ job, polling, onCancel }: JobDetailProps) {
  const [tab, setTab] = useState<Tab>("preview");
  const [copied, setCopied] = useState(false);

  useEffect(() => {
    setTab("preview");
    setCopied(false);
  }, [job?.id]);

  if (!job) {
    return (
      <div className="card detail-panel detail-empty-state">
        <div className="empty-hero-icon" aria-hidden>
          <svg width="48" height="48" viewBox="0 0 48 48" fill="none">
            <rect x="8" y="12" width="32" height="24" rx="4" stroke="currentColor" strokeWidth="2" />
            <path d="M20 22h12M20 28h8" stroke="currentColor" strokeWidth="2" strokeLinecap="round" />
          </svg>
        </div>
        <h2>Your blog will appear here</h2>
        <p>Paste a YouTube link on the left, then we will extract captions and generate a full SEO blog post with AI.</p>
        <ol className="how-steps">
          <li>Video must have captions enabled</li>
          <li>Non-English videos are summarized in English first</li>
          <li>Long videos may take several minutes</li>
        </ol>
      </div>
    );
  }

  const inProgress = isActiveJob(job.status);
  const artifacts = job.artifacts;
  const completed = job.status === "completed" && artifacts;

  async function copyMarkdown() {
    if (!artifacts?.markdown) return;
    await navigator.clipboard.writeText(artifacts.markdown);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  }

  function downloadMarkdown() {
    if (!artifacts?.markdown) return;
    const blob = new Blob([artifacts.markdown], { type: "text/markdown" });
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = `${(artifacts.title || "blog").slice(0, 40).replace(/[^\w]+/g, "-")}.md`;
    a.click();
    URL.revokeObjectURL(a.href);
  }

  return (
    <div className="card detail-panel">
      <header className="detail-header">
        <div className="detail-header-text">
          <div className="detail-title-row">
            <h2>{job.video_title || `Video ${job.video_id}`}</h2>
            <StatusBadge status={job.status} pulse={inProgress} />
          </div>
          <a
            className="detail-link"
            href={job.youtube_url}
            target="_blank"
            rel="noreferrer"
          >
            Open on YouTube
            <svg width="14" height="14" viewBox="0 0 14 14" fill="none" aria-hidden>
              <path d="M3 11L11 3M11 3H5M11 3V9" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" />
            </svg>
          </a>
        </div>
        {inProgress && onCancel && (
          <button type="button" className="btn btn-danger-outline" onClick={() => onCancel(job)}>
            Cancel job
          </button>
        )}
      </header>

      {job.status === "failed" && job.error_message && (
        <div className="alert alert-error">
          <strong>Conversion failed</strong>
          <p>{job.error_message}</p>
        </div>
      )}

      {job.status === "cancelled" && (
        <div className="alert alert-info">This conversion was cancelled.</div>
      )}

      {inProgress && (
        <div className="progress-block">
          <PipelineProgress status={job.status} />
          <p className="progress-message">
            <span className="spinner" />
            {statusMessage(job.status)}
            {polling && <span className="live-badge">Live</span>}
          </p>
        </div>
      )}

      {completed && (
        <div className="stats-row">
          <div className="stat">
            <span className="stat-value">{wordCount(artifacts.content).toLocaleString()}</span>
            <span className="stat-label">blog words</span>
          </div>
          <div className="stat-divider" aria-hidden />
          <div className="stat">
            <span className="stat-value">{wordCount(artifacts.transcript).toLocaleString()}</span>
            <span className="stat-label">transcript words</span>
          </div>
          <div className="stat-divider" aria-hidden />
          <div className="stat">
            <span className="stat-value">{Math.max(1, Math.ceil(wordCount(artifacts.content) / 200))}</span>
            <span className="stat-label">min read</span>
          </div>
        </div>
      )}

      {artifacts && (
        <>
          <nav className="tabs" aria-label="Blog sections">
            {(
              [
                { id: "preview", label: "Preview" },
                { id: "content", label: "Article" },
                { id: "transcript", label: "Transcript" },
                { id: "meta", label: "SEO" },
              ] as const
            ).map((t) => (
              <button
                key={t.id}
                type="button"
                className={`tab ${tab === t.id ? "active" : ""}`}
                onClick={() => setTab(t.id)}
              >
                {t.label}
              </button>
            ))}
          </nav>

          <div className="tab-toolbar">
            <button type="button" className="btn btn-secondary btn-sm" onClick={copyMarkdown}>
              {copied ? "Copied" : "Copy Markdown"}
            </button>
            <button type="button" className="btn btn-secondary btn-sm" onClick={downloadMarkdown}>
              Download .md
            </button>
          </div>

          <div className="tab-content">
            {tab === "preview" && (
              <>
                <div className="meta-preview-box">
                  <h3>Generated metadata</h3>
                  <div className="meta-preview-row">
                    <label>SEO title</label>
                    <p>{artifacts.title}</p>
                  </div>
                  <div className="meta-preview-row">
                    <label>Meta description</label>
                    <p>{artifacts.meta_description}</p>
                  </div>
                  <div className="meta-preview-row">
                    <label>Source</label>
                    <p>
                      <a href={job.youtube_url} target="_blank" rel="noreferrer">
                        {job.youtube_url}
                      </a>
                    </p>
                  </div>
                </div>
                <article className="markdown-body prose">
                  <ReactMarkdown>{artifacts.markdown}</ReactMarkdown>
                </article>
              </>
            )}

            {tab === "content" && (
              <article className="markdown-body prose">
                <h1>{artifacts.title}</h1>
                <blockquote>{artifacts.description}</blockquote>
                <ReactMarkdown>{artifacts.content}</ReactMarkdown>
                <h2>Conclusion</h2>
                <p>{artifacts.conclusion}</p>
              </article>
            )}

            {tab === "transcript" && (
              <div className="transcript-panel">
                <p className="transcript-note">Original captions from YouTube (source material).</p>
                <div className="transcript-box">{artifacts.transcript}</div>
              </div>
            )}

            {tab === "meta" && (
              <div className="meta-grid">
                <div className="meta-card">
                  <label>Blog title</label>
                  <p>{artifacts.title}</p>
                </div>
                <div className="meta-card">
                  <label>Meta description</label>
                  <p>{artifacts.meta_description}</p>
                </div>
                <div className="meta-card meta-card-wide">
                  <label>Intro blurb</label>
                  <p>{artifacts.description}</p>
                </div>
              </div>
            )}
          </div>
        </>
      )}

      {!artifacts && !inProgress && job.status !== "failed" && job.status !== "cancelled" && (
        <p className="muted-center">No output yet.</p>
      )}
    </div>
  );
}
