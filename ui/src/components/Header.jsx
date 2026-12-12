import React from "react";
import "../styles/header.css";

const STEPS = [
  { id: "upload", number: "01", label: "Upload" },
  { id: "processing", number: "02", label: "Processing" },
  { id: "pid", number: "03", label: "P&ID Analysis" },
  { id: "results", number: "04", label: "Results" },
];

export default function Header({
  currentStep,
  jobId,
  jobStatus,
  onNavigate,
  onReset,
}) {
  const currentIndex = STEPS.findIndex((s) => s.id === currentStep);
  const isCompleted = jobStatus === "completed";
  const isProcessing = jobStatus === "processing";
  const isFailed = jobStatus === "failed";

  // Determine if previous is enabled
  const canGoPrevious = currentIndex > 0;

  // Determine if next is enabled
  let canGoNext = false;
  let nextTooltip = "";

  if (currentStep === "upload") {
    if (jobId && isCompleted) {
      canGoNext = true;
    } else if (jobId && isProcessing) {
      canGoNext = true;
    } else {
      canGoNext = false;
      nextTooltip = "Upload a P&ID and IO list to start processing";
    }
  } else if (currentStep === "processing") {
    if (isCompleted) {
      canGoNext = true;
    } else if (isFailed) {
      canGoNext = false;
      nextTooltip = "Processing failed. Cannot proceed.";
    } else {
      canGoNext = false;
      nextTooltip = "Processing in progress. Please wait for completion.";
    }
  } else if (currentStep === "pid") {
    if (isCompleted) {
      canGoNext = true;
    } else {
      canGoNext = false;
      nextTooltip = "Results are not ready yet.";
    }
  } else if (currentStep === "results") {
    canGoNext = false;
    nextTooltip = "Already at final workflow step";
  }

  function handlePrevious() {
    if (!canGoPrevious) return;
    const prevStep = STEPS[currentIndex - 1].id;
    onNavigate(prevStep);
  }

  function handleNext() {
    if (!canGoNext) return;
    if (currentStep === "upload") {
      onNavigate(isCompleted ? "pid" : "processing");
    } else if (currentStep === "processing") {
      onNavigate("pid");
    } else if (currentStep === "pid") {
      onNavigate("results");
    }
  }

  function handleStepClick(stepId) {
    if (stepId === currentStep) return;

    // Allow jumping if job is completed, or back to upload at any time
    if (stepId === "upload") {
      onNavigate("upload");
      return;
    }

    if (!jobId) return;

    if (stepId === "processing") {
      onNavigate("processing");
      return;
    }

    if (isCompleted && (stepId === "pid" || stepId === "results")) {
      onNavigate(stepId);
    }
  }

  return (
    <header className="ut-nav-header">
      <div className="ut-container ut-nav-header-inner">
        {/* BRAND */}
        <div
          className="ut-nav-brand"
          onClick={() => onNavigate("upload")}
          role="button"
          tabIndex={0}
          title="Return to UNTANGLE Home"
        >
          <div className="ut-nav-logo">U</div>
          <div>
            <div className="ut-nav-brand-title">UNTANGLE</div>
            <div className="ut-nav-brand-sub">Process Engineering AI</div>
          </div>
        </div>

        {/* WORKFLOW STEPPER */}
        <nav className="ut-nav-stepper" aria-label="Workflow Steps">
          {STEPS.map((stepItem, idx) => {
            const isCurrent = stepItem.id === currentStep;
            const isPast =
              isCompleted ||
              idx < currentIndex ||
              (jobId && stepItem.id === "upload");

            const isClickable =
              stepItem.id === "upload" ||
              (jobId && stepItem.id === "processing") ||
              (isCompleted && (stepItem.id === "pid" || stepItem.id === "results"));

            return (
              <React.Fragment key={stepItem.id}>
                {idx > 0 && (
                  <div
                    className={`ut-stepper-line ${
                      isPast ? "is-passed" : ""
                    }`}
                  />
                )}
                <button
                  type="button"
                  className={`ut-stepper-node ${
                    isCurrent ? "is-active" : ""
                  } ${isPast ? "is-complete" : ""} ${
                    isClickable ? "is-clickable" : ""
                  }`}
                  onClick={() => isClickable && handleStepClick(stepItem.id)}
                  disabled={!isClickable}
                  title={
                    isClickable
                      ? `Navigate to ${stepItem.label}`
                      : `${stepItem.label} (Not available yet)`
                  }
                >
                  <span className="ut-stepper-num">
                    {isPast && !isCurrent ? "✓" : stepItem.number}
                  </span>
                  <span className="ut-stepper-label">{stepItem.label}</span>
                </button>
              </React.Fragment>
            );
          })}
        </nav>

        {/* CONTROLS: PREVIOUS, NEXT, JOB INFO */}
        <div className="ut-nav-actions">
          {jobId && (
            <div className="ut-nav-job-badge" title={`Active Job ID: ${jobId}`}>
              <span className="ut-nav-job-dot" />
              <span className="ut-nav-job-text">
                JOB: {jobId.slice(0, 8)}...
              </span>
            </div>
          )}

          <div className="ut-nav-buttons">
            <button
              type="button"
              className="ut-nav-btn ut-nav-btn-prev"
              onClick={handlePrevious}
              disabled={!canGoPrevious}
              title={
                canGoPrevious
                  ? `Go back to ${STEPS[currentIndex - 1]?.label}`
                  : "You are on the first step"
              }
            >
              <span>←</span>
              <span>Back</span>
            </button>

            <button
              type="button"
              className="ut-nav-btn ut-nav-btn-next"
              onClick={handleNext}
              disabled={!canGoNext}
              title={nextTooltip || "Continue to next step"}
            >
              <span>Continue</span>
              <span>→</span>
            </button>
          </div>

          {jobId && onReset && (
            <button
              type="button"
              className="ut-nav-reset-btn"
              onClick={onReset}
              title="Start a new P&ID analysis and clear the current job"
            >
              New Analysis
            </button>
          )}
        </div>
      </div>
    </header>
  );
}
