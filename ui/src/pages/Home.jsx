import React, { useEffect, useState } from "react";

import UploadPanel from "../components/UploadPanel";
import { listJobs } from "../services/api";
import "../styles/home.css";

function formatJobTimestamp(isoValue) {
  if (!isoValue) return "Saved workspace";
  const date = new Date(isoValue);
  if (Number.isNaN(date.getTime())) return "Saved workspace";
  return date.toLocaleString(undefined, {
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

export default function Home({
  onProcessingStart,
  jobId,
  jobStatus,
  onNavigate,
  onOpenJob,
}) {
  const isCompleted = jobStatus === "completed";
  const isProcessing = jobStatus === "processing";
  const [recentJobs, setRecentJobs] = useState([]);

  useEffect(() => {
    let active = true;
    listJobs("completed", 6)
      .then((res) => {
        if (!active || !Array.isArray(res?.jobs)) return;
        setRecentJobs(res.jobs);
      })
      .catch(() => {
        // Keep home clean if backend is not reachable yet
      });
    return () => {
      active = false;
    };
  }, [jobId, jobStatus]);

  const visibleRecentJobs = recentJobs
    .filter((item) => item?.id && item.id !== jobId)
    .slice(0, 4);

  return (
    <main className="ut-home">
      <div className="ut-home-grid" />

      <div className="ut-container ut-home-content">
        <section className="ut-home-hero ut-slide-up">
          <div className="ut-eyebrow">
            AI-POWERED PROCESS ENGINEERING
          </div>

          <h1 className="ut-home-title">
            UNTANGLE
          </h1>

          <p className="ut-home-tagline">
            Customer P&amp;ID in.
            <span> Simplified process sketch out.</span>
          </p>

          <p className="ut-home-description">
            Transform complex P&amp;IDs into clean, validated process sketches
            while preserving equipment, instruments, connections, and flow
            intelligence.
          </p>

          <div className="ut-home-badges">
            <div className="ut-home-badge">
              <span className="ut-home-badge-dot" />
              Computer Vision
            </div>

            <div className="ut-home-badge">
              <span className="ut-home-badge-dot" />
              Topology Intelligence
            </div>

            <div className="ut-home-badge">
              <span className="ut-home-badge-dot" />
              Automated Validation
            </div>
          </div>
        </section>

        {/* ACTIVE JOB BANNER (IF RETURNING TO HOME) */}
        {jobId && (isCompleted || isProcessing) && onNavigate && (
          <section className="ut-active-job-banner ut-slide-up">
            <div className="ut-active-job-info">
              <div className="ut-active-job-kicker">
                <span className={`ut-active-job-dot ${isCompleted ? "is-done" : "is-running"}`} />
                ACTIVE JOB DETECTED
              </div>

              <div className="ut-active-job-message">
                <strong>{isCompleted ? "Analysis Complete" : "Processing in Progress"}</strong>
                <span className="ut-active-job-id" title={jobId}>
                  Job ID: {jobId}
                </span>
              </div>

              <div className="ut-active-job-subtext">
                {isCompleted
                  ? "Your simplified process sketch and IO validation report are ready."
                  : "Pipeline is analyzing your drawing and IO list."}
              </div>
            </div>

            <div className="ut-active-job-actions">
              <button
                type="button"
                className="ut-active-job-btn"
                onClick={() => onNavigate(isCompleted ? "results" : "processing")}
              >
                <span>{isCompleted ? "View Results" : "Track Progress"}</span>
                <span>→</span>
              </button>
            </div>
          </section>
        )}

        <section className="ut-home-upload ut-slide-up">
          <UploadPanel
            onProcessingStart={onProcessingStart}
          />
        </section>

        <section className="ut-home-flow ut-slide-up">
          <div className="ut-home-flow-item">
            <strong>01</strong>
            <span>Upload</span>
          </div>

          <div className="ut-home-flow-line" />

          <div className="ut-home-flow-item">
            <strong>02</strong>
            <span>Understand</span>
          </div>

          <div className="ut-home-flow-line" />

          <div className="ut-home-flow-item">
            <strong>03</strong>
            <span>Simplify</span>
          </div>

          <div className="ut-home-flow-line" />

          <div className="ut-home-flow-item">
            <strong>04</strong>
            <span>Validate</span>
          </div>
        </section>

        {visibleRecentJobs.length > 0 && onOpenJob && (
          <section className="ut-recent-jobs ut-slide-up">
            <div className="ut-recent-jobs-header">
              <div>
                <div className="ut-recent-jobs-eyebrow">WORKSPACE HISTORY</div>
                <h2>Recent Completed Analyses</h2>
              </div>
              <span>Click any job to open its P&amp;ID analysis or simplified sketch</span>
            </div>

            <div className="ut-recent-jobs-list">
              {visibleRecentJobs.map((item) => (
                <div className="ut-recent-job-row" key={item.id}>
                  <div className="ut-recent-job-meta">
                    <div className="ut-recent-job-id-row">
                      <span className="ut-recent-job-badge">
                        {item.partial_output ? "PARTIAL" : "COMPLETED"}
                      </span>
                      <strong title={item.id}>{item.id}</strong>
                    </div>
                    <small>{formatJobTimestamp(item.updated_at || item.created_at)}</small>
                  </div>

                  <div className="ut-recent-job-actions">
                    <button
                      type="button"
                      className="ut-nav-btn ut-nav-btn-prev"
                      onClick={() => onOpenJob(item.id, "pid")}
                    >
                      Inspect P&amp;ID
                    </button>
                    <button
                      type="button"
                      className="ut-nav-btn ut-nav-btn-next"
                      onClick={() => onOpenJob(item.id, "results")}
                    >
                      <span>View Results</span>
                      <span>→</span>
                    </button>
                  </div>
                </div>
              ))}
            </div>
          </section>
        )}
      </div>
    </main>
  );
}
