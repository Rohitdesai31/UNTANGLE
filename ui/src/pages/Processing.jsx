import React, { useEffect, useState } from "react";

import {
  getJobStatus,
  getJobResults,
} from "../services/api";

import "../styles/processing.css";

const PIPELINE_STAGES = [
  {
    id: "upload",
    number: "01",
    title: "INPUT",
    description: "Files received",
  },
  {
    id: "vision",
    number: "02",
    title: "VISION",
    description: "P&ID understanding",
  },
  {
    id: "ocr",
    number: "03",
    title: "OCR",
    description: "Instrument recognition",
  },
  {
    id: "topology",
    number: "04",
    title: "TOPOLOGY",
    description: "Process graph",
  },
  {
    id: "simplification",
    number: "05",
    title: "SIMPLIFICATION",
    description: "Sketch generation",
  },
  {
    id: "validation",
    number: "06",
    title: "VALIDATION",
    description: "Engineering checks",
  },
];

export default function Processing({
  jobId,
  onComplete,
  onNavigate,
  onReset,
}) {
  const [error, setError] = useState("");
  const [completed, setCompleted] = useState(false);
  const [activeStage, setActiveStage] = useState(1);
  const [elapsedSeconds, setElapsedSeconds] = useState(0);

  useEffect(() => {
    if (completed || error) {
      return undefined;
    }

    const timer = setInterval(() => {
      setElapsedSeconds((seconds) => seconds + 1);
    }, 1000);

    return () => clearInterval(timer);
  }, [completed, error]);

  useEffect(() => {
    if (completed) {
      return undefined;
    }

    const stageTimer = setInterval(() => {
      setActiveStage((current) => {
        if (current >= PIPELINE_STAGES.length - 1) {
          return current;
        }

        return current + 1;
      });
    }, 1800);

    return () => clearInterval(stageTimer);
  }, [completed]);

  const stageIndexByBackend = {
    created: 0,
    upload: 0,
    uploaded: 0,
    vision: 1,
    ocr: 2,
    topology: 3,
    simplification: 4,
    validation: 5,
    completed: 5,
  };

  useEffect(() => {
    let active = true;
    let timeoutId = null;

    async function checkProcessing() {
      try {
        const statusResponse = await getJobStatus(jobId);

        if (!active) {
          return;
        }

        if (statusResponse.stage && stageIndexByBackend[statusResponse.stage] !== undefined) {
          const backendIdx = stageIndexByBackend[statusResponse.stage];
          setActiveStage((prev) => Math.max(prev, backendIdx));
        }

        if (statusResponse.status === "completed") {
          setCompleted(true);
          setActiveStage(PIPELINE_STAGES.length - 1);

          await getJobResults(jobId);

          if (active && onComplete) {
            onComplete(jobId);
          }

          return;
        }

        if (statusResponse.status === "failed") {
          setError(
            statusResponse.error ||
            statusResponse.message ||
            "UNTANGLE processing failed."
          );

          return;
        }

        timeoutId = setTimeout(checkProcessing, 1000);
      } catch (err) {
        if (active) {
          setError(
            err instanceof Error
              ? err.message
              : "Unable to check processing status."
          );
        }
      }
    }

    checkProcessing();

    return () => {
      active = false;

      if (timeoutId) {
        clearTimeout(timeoutId);
      }
    };
  }, [jobId, onComplete]);

  const progress = completed
    ? 100
    : Math.min(
        92,
        Math.max(
          8,
          ((activeStage + 1) /
            PIPELINE_STAGES.length) *
            88
        )
      );

  return (
    <main className="ut-processing">
      <div className="ut-processing-grid" />

      <div className="ut-processing-orb ut-processing-orb-one" />
      <div className="ut-processing-orb ut-processing-orb-two" />

      <div className="ut-container ut-processing-container">

        <section className="ut-processing-header ut-slide-up">
          <div className="ut-processing-eyebrow">
            UNTANGLE / PROCESSING ENGINE
          </div>

          <h1 className="ut-processing-title">
            Understanding your process
          </h1>

          <p className="ut-processing-description">
            UNTANGLE is analyzing the engineering documents,
            reconstructing process topology, and preparing
            a validated simplified sketch.
          </p>

          <div className="ut-processing-meta">
            <div className="ut-processing-job">
              <span>JOB</span>
              <strong>{jobId}</strong>
            </div>

            <div className="ut-processing-time">
              <span>ELAPSED</span>
              <strong>
                {String(
                  Math.floor(elapsedSeconds / 60)
                ).padStart(2, "0")}
                :
                {String(
                  elapsedSeconds % 60
                ).padStart(2, "0")}
              </strong>
            </div>

            <div
              className={`ut-processing-live ${
                error ? "is-failed" : completed ? "is-complete" : ""
              }`}
            >
              <span className="ut-live-dot" />
              {error ? "FAILED" : completed ? "COMPLETE" : "LIVE"}
            </div>
          </div>
        </section>

        <section className="ut-pipeline-card ut-card ut-slide-up">

          <div className="ut-pipeline-top">
            <div>
              <div className="ut-pipeline-label">
                INTELLIGENT PIPELINE
              </div>

              <div className="ut-pipeline-heading">
                {error
                  ? "Pipeline halted — review error details below"
                  : completed
                  ? "All 6 engineering stages completed"
                  : `Stage ${activeStage + 1} of ${PIPELINE_STAGES.length} • ${
                      PIPELINE_STAGES[activeStage]?.description || "Processing"
                    }`}
              </div>
            </div>

            <div className="ut-pipeline-progress-text">
              {completed ? "100%" : `${Math.round(progress)}%`}
            </div>
          </div>

          <div className="ut-pipeline-progress">
            <div
              className="ut-pipeline-progress-fill"
              style={{
                width: `${progress}%`,
              }}
            />
          </div>

          <div className="ut-pipeline">

            <div className="ut-pipeline-line">
              <div
                className="ut-pipeline-line-fill"
                style={{
                  width: `${progress}%`,
                }}
              />
            </div>

            {PIPELINE_STAGES.map(
              (stage, index) => {
                const isComplete =
                  completed || index < activeStage;

                const isActive =
                  !completed &&
                  index === activeStage;

                return (
                  <div
                    className={`ut-pipeline-stage ${
                      isComplete
                        ? "is-complete"
                        : ""
                    } ${
                      isActive
                        ? "is-active"
                        : ""
                    }`}
                    key={stage.id}
                  >
                    <div className="ut-stage-node">
                      {isComplete ? (
                        <span className="ut-stage-check">
                          ✓
                        </span>
                      ) : (
                        <span>
                          {stage.number}
                        </span>
                      )}
                    </div>

                    <div className="ut-stage-content">
                      <div className="ut-stage-title">
                        {stage.title}
                      </div>

                      <div className="ut-stage-description">
                        {stage.description}
                      </div>

                      {isActive && (
                        <div className="ut-stage-processing">
                          <span />
                          Processing
                        </div>
                      )}

                      {isComplete && (
                        <div className="ut-stage-complete">
                          Complete
                        </div>
                      )}
                    </div>
                  </div>
                );
              }
            )}

          </div>
        </section>

        <section className="ut-processing-status-grid ut-slide-up">

          <div className="ut-status-card">
            <div className="ut-status-icon">
              AI
            </div>

            <div>
              <span>ANALYSIS MODE</span>
              <strong>Engineering Intelligence</strong>
            </div>
          </div>

          <div className="ut-status-card">
            <div className="ut-status-icon">
              CV
            </div>

            <div>
              <span>DOCUMENT VISION</span>
              <strong>P&amp;ID Structure Detection</strong>
            </div>
          </div>

          <div className="ut-status-card">
            <div className="ut-status-icon">
              ✓
            </div>

            <div>
              <span>VALIDATION</span>
              <strong>Preservation Checks Enabled</strong>
            </div>
          </div>

        </section>

        {!error && (
          <div className="ut-processing-message">
            <span className="ut-processing-message-dot" />
            Do not close this window while UNTANGLE is processing
            your documents.
          </div>
        )}

        {error && (
          <div className="ut-processing-error">
            <div className="ut-processing-error-icon">
              !
            </div>

            <div>
              <strong>Processing failed</strong>
              <span>{error}</span>
            </div>
          </div>
        )}

        {/* WORKFLOW NAVIGATION FOOTER */}
        <section className="ut-processing-footer ut-slide-up">
          {onNavigate && (
            <button
              type="button"
              className="ut-nav-btn ut-nav-btn-prev"
              onClick={() => onNavigate("upload")}
              title="Return to Home (preserves active processing job)"
            >
              <span>←</span>
              <span>Back to Upload</span>
            </button>
          )}

          <div className="ut-processing-footer-actions">
            {error && onReset && (
              <button
                type="button"
                className="ut-processing-retry-btn"
                onClick={onReset}
              >
                Start New Analysis
              </button>
            )}

            {completed && onNavigate && (
              <button
                type="button"
                className="ut-nav-btn ut-nav-btn-next"
                onClick={() => onNavigate("pid")}
              >
                <span>Open P&amp;ID Analysis</span>
                <span>→</span>
              </button>
            )}
          </div>
        </section>

      </div>
    </main>
  );
}
