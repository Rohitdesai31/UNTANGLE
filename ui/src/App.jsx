import React, { useCallback, useEffect, useState } from "react";

import Header from "./components/Header";
import Home from "./pages/Home";
import Processing from "./pages/Processing";
import PidAnalysis from "./pages/PidAnalysis";
import Results from "./pages/Results";

import { getJobStatus } from "./services/api";
import {
  getStoredJobId,
  setStoredJobId,
  getStoredStep,
  setStoredStep,
  getStoredSelectedTag,
  setStoredSelectedTag,
  clearWorkflowState,
  getUrlParams,
  updateUrl,
} from "./services/storage";

export default function App() {
  // Initialize state from URL params or localStorage
  const urlParams = getUrlParams();
  const initialJobId = urlParams.jobId || getStoredJobId();
  const initialStep = urlParams.step || getStoredStep() || "upload";
  const initialTag = urlParams.tag || getStoredSelectedTag();

  const [step, setStep] = useState(initialStep);
  const [jobId, setJobId] = useState(initialJobId);
  const [selectedTag, setSelectedTag] = useState(initialTag);
  const [jobStatus, setJobStatus] = useState(null);
  const [restoring, setRestoring] = useState(Boolean(initialJobId));
  const [restoreError, setRestoreError] = useState("");

  // Restore and validate job state on application startup
  useEffect(() => {
    let active = true;

    async function restoreWorkflow() {
      if (!initialJobId) {
        setRestoring(false);
        return;
      }

      try {
        const statusRes = await getJobStatus(initialJobId);
        if (!active) return;

        const currentStatus = statusRes.status;
        setJobStatus(currentStatus);

        if (currentStatus === "completed") {
          // If stored step is valid, keep it; if it was "processing" or "upload", go to results
          let targetStep = initialStep;
          if (targetStep === "processing" || targetStep === "upload") {
            targetStep = "results";
          }
          setStep(targetStep);
          setStoredStep(targetStep);
          updateUrl(targetStep, initialJobId, initialTag);
        } else if (
          currentStatus === "processing" ||
          currentStatus === "created" ||
          currentStatus === "uploaded"
        ) {
          // Resume polling on processing page without creating duplicate job
          setStep("processing");
          setStoredStep("processing");
          updateUrl("processing", initialJobId, null);
        } else if (currentStatus === "failed") {
          setRestoreError(
            statusRes.message || "UNTANGLE processing failed for this job."
          );
          setStep("processing");
        }
      } catch (err) {
        if (!active) return;
        // Invalid or expired job ID
        const message =
          err instanceof Error
            ? err.message
            : `Job '${initialJobId}' was not found or has expired.`;
        setRestoreError(message);
        clearWorkflowState();
        setJobId(null);
        setStep("upload");
        updateUrl("upload", null, null);
      } finally {
        if (active) {
          setRestoring(false);
        }
      }
    }

    restoreWorkflow();

    return () => {
      active = false;
    };
  }, []);

  // Listen to browser Back and Forward navigation (popstate)
  useEffect(() => {
    function handlePopState(event) {
      if (event.state && event.state.step) {
        setStep(event.state.step);
        if (event.state.jobId !== undefined) {
          setJobId(event.state.jobId);
          setStoredJobId(event.state.jobId);
        }
        if (event.state.tag !== undefined) {
          setSelectedTag(event.state.tag);
          setStoredSelectedTag(event.state.tag);
        }
      } else {
        const params = getUrlParams();
        if (params.step) {
          setStep(params.step);
          setStoredStep(params.step);
        }
        if (params.jobId !== undefined) {
          setJobId(params.jobId);
          setStoredJobId(params.jobId);
        }
        if (params.tag !== undefined) {
          setSelectedTag(params.tag);
          setStoredSelectedTag(params.tag);
        }
      }
    }

    window.addEventListener("popstate", handlePopState);
    return () => window.removeEventListener("popstate", handlePopState);
  }, []);

  // Navigation handlers
  const handleNavigate = useCallback(
    (newStep) => {
      setStep(newStep);
      setStoredStep(newStep);
      updateUrl(newStep, jobId, selectedTag);
    },
    [jobId, selectedTag]
  );

  const handleSelectTag = useCallback(
    (tag) => {
      setSelectedTag(tag);
      setStoredSelectedTag(tag);
      updateUrl(step, jobId, tag);
    },
    [step, jobId]
  );

  function handleProcessingStart(id) {
    setJobId(id);
    setStoredJobId(id);
    setJobStatus("processing");
    setRestoreError("");
    setStep("processing");
    setStoredStep("processing");
    updateUrl("processing", id, null);
  }

  function handleProcessingComplete(id) {
    setJobId(id);
    setStoredJobId(id);
    setJobStatus("completed");
    setStep("pid");
    setStoredStep("pid");
    updateUrl("pid", id, null);
  }

  function handleViewResults() {
    setStep("results");
    setStoredStep("results");
    updateUrl("results", jobId, selectedTag);
  }

  function handleReset() {
    clearWorkflowState();
    setJobId(null);
    setJobStatus(null);
    setSelectedTag(null);
    setRestoreError("");
    setStep("upload");
    updateUrl("upload", null, null);
  }

  function handleOpenExistingJob(selectedJobId, targetStep = "results") {
    if (!selectedJobId) return;
    setJobId(selectedJobId);
    setStoredJobId(selectedJobId);
    setJobStatus("completed");
    setSelectedTag(null);
    setStoredSelectedTag(null);
    setRestoreError("");
    setStep(targetStep);
    setStoredStep(targetStep);
    updateUrl(targetStep, selectedJobId, null);
  }

  // Choose page component
  let page;

  if (restoring) {
    page = (
      <main className="ut-home">
        <div className="ut-container" style={{ padding: "80px 0", textAlign: "center" }}>
          <div className="ut-results-loading ut-fade-in">
            <div className="ut-loading-orbit">
              <div className="ut-loading-ring" />
              <div className="ut-loading-core">U</div>
            </div>
            <div className="ut-results-loading-title" style={{ marginTop: "24px" }}>
              Restoring UNTANGLE workspace...
            </div>
            <p style={{ color: "var(--ut-text-muted)" }}>
              Checking active job status and retrieving results.
            </p>
          </div>
        </div>
      </main>
    );
  } else if (step === "processing" && jobId) {
    page = (
      <Processing
        jobId={jobId}
        onComplete={handleProcessingComplete}
        onNavigate={handleNavigate}
        onReset={handleReset}
      />
    );
  } else if (step === "pid" && jobId) {
    page = (
      <PidAnalysis
        jobId={jobId}
        onViewResults={handleViewResults}
        onNavigate={handleNavigate}
      />
    );
  } else if (step === "results" && jobId) {
    page = (
      <Results
        jobId={jobId}
        onProcessAnother={handleReset}
        selectedTag={selectedTag}
        onSelectTag={handleSelectTag}
        onNavigate={handleNavigate}
      />
    );
  } else {
    page = (
      <Home
        onProcessingStart={handleProcessingStart}
        jobId={jobId}
        jobStatus={jobStatus}
        onNavigate={handleNavigate}
        onOpenJob={handleOpenExistingJob}
      />
    );
  }

  return (
    <div className="ut-app">
      {/* GLOBAL WORKFLOW NAVIGATION HEADER */}
      <Header
        currentStep={step}
        jobId={jobId}
        jobStatus={jobStatus}
        onNavigate={handleNavigate}
        onReset={handleReset}
      />

      {/* RESTORE ERROR NOTIFICATION BANNER */}
      {restoreError && (
        <div
          className="ut-container"
          style={{
            marginTop: "16px",
            padding: "14px 20px",
            background: "rgba(220, 38, 38, 0.08)",
            border: "1px solid rgba(220, 38, 38, 0.25)",
            borderRadius: "var(--ut-radius-md)",
            display: "flex",
            alignItems: "center",
            justifyContent: "space-between",
            gap: "16px",
            flexWrap: "wrap",
          }}
        >
          <div style={{ color: "var(--ut-danger)", fontSize: "13px", fontWeight: 600 }}>
            <strong style={{ marginRight: "6px" }}>Notice:</strong>
            {restoreError}
          </div>
          <button
            type="button"
            className="ut-nav-btn"
            style={{ padding: "6px 14px", fontSize: "12px" }}
            onClick={handleReset}
          >
            Start New Analysis
          </button>
        </div>
      )}

      {page}
    </div>
  );
}
