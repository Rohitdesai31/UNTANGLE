import React, { useState } from "react";

import PidViewer from "../components/PidViewer";
import "../styles/pid-analysis.css";

export default function PidAnalysis({
  jobId,
  onViewResults,
  onNavigate,
}) {
  const [selectedOriginalId, setSelectedOriginalId] = useState(null);

  function handleViewResults() {
    if (onViewResults) {
      onViewResults();
    } else if (onNavigate) {
      onNavigate("results");
    }
  }

  function handlePrevious() {
    if (onNavigate) {
      onNavigate("processing");
    }
  }

  return (
    <main className="ut-pid-analysis">
      <div className="ut-pid-analysis-grid" />

      <div className="ut-container ut-pid-analysis-container">

        <section className="ut-pid-analysis-header ut-slide-up">
          <div>
            <div className="ut-pid-analysis-eyebrow">
              STEP 03 • P&amp;ID ANALYSIS
            </div>

            <h1 className="ut-pid-analysis-title">
              P&amp;ID Analysis
            </h1>

            <p className="ut-pid-analysis-description">
              Inspect the engineering drawing and review detected
              equipment, instruments, process lines, and OCR results
              before viewing the simplified process sketch.
            </p>
          </div>

          <div className="ut-pid-analysis-job">
            <span>JOB</span>
            <strong>{jobId}</strong>
          </div>
        </section>

        <section className="ut-pid-analysis-workspace ut-slide-up">
          <PidViewer
            jobId={jobId}
            selectedOriginalId={selectedOriginalId}
            onSelectionChange={setSelectedOriginalId}
          />
        </section>

        <div className="ut-pid-analysis-footer ut-slide-up">
          <div className="ut-pid-analysis-footer-info">
            <span className="ut-footer-dot" />
            Analysis data loaded from the UNTANGLE pipeline
          </div>

          <div style={{ display: "flex", alignItems: "center", gap: "12px", flexWrap: "wrap" }}>
            {onNavigate && (
              <button
                type="button"
                className="ut-nav-btn ut-nav-btn-prev"
                onClick={handlePrevious}
              >
                <span>←</span>
                <span>Back to Processing</span>
              </button>
            )}

            <button
              type="button"
              className="ut-results-button"
              onClick={handleViewResults}
            >
              <span>View Simplified Results</span>
              <span>→</span>
            </button>
          </div>
        </div>

      </div>
    </main>
  );
}
