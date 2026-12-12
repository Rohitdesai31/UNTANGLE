import React, { useCallback, useEffect, useState } from "react";

import {
  getAuditUrl,
  getGraphUrl,
  getJobResults,
  getSketchUrl,
} from "../services/api";

import SketchViewer from "../components/SketchViewer";
import PidViewer from "../components/PidViewer";
import TagTable from "../components/TagTable";
import AuditReport from "../components/AuditReport";

import "../styles/results.css";

export default function Results({
  jobId,
  onProcessAnother,
  selectedTag: propSelectedTag,
  onSelectTag: propOnSelectTag,
  onNavigate,
}) {
  const [results, setResults] = useState(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  const [selectedOriginalId, setSelectedOriginalId] = useState(null);
  const [localSelectedTag, setLocalSelectedTag] = useState(null);
  const [graphOpen, setGraphOpen] = useState(false);
  const [coverageOpen, setCoverageOpen] = useState(false);

  const selectedTag = propSelectedTag !== undefined ? propSelectedTag : localSelectedTag;

  const handleSelectTag = useCallback((tag) => {
    if (propOnSelectTag) {
      propOnSelectTag(tag);
    } else {
      setLocalSelectedTag(tag);
    }
  }, [propOnSelectTag]);

  useEffect(() => {
    async function loadResults() {
      try {
        setLoading(true);
        setError("");

        const response = await getJobResults(jobId);
        setResults(response.results);
      } catch (err) {
        setError(
          err instanceof Error
            ? err.message
            : "Unable to load UNTANGLE results."
        );
      } finally {
        setLoading(false);
      }
    }

    if (jobId) {
      loadResults();
    }
  }, [jobId]);

  const handleSelectOriginal = useCallback(
    (originalId) => {
      setSelectedOriginalId(originalId);
      if (originalId && results) {
        const node =
          results.graph?.nodes?.find((n) => n.id === originalId) ||
          results.graph_simple?.nodes?.find((n) => n.id === originalId);
        if (node?.tag || node?.id) {
          handleSelectTag(node.tag || node.id);
        }
      } else if (!originalId) {
        handleSelectTag(null);
      }
    },
    [results, handleSelectTag]
  );

  if (loading) {
    return (
      <main className="ut-results-page">
        <div className="ut-container">
          <div className="ut-results-loading ut-fade-in">
            <div className="ut-loading-orbit">
              <div className="ut-loading-ring" />
              <div className="ut-loading-core">U</div>
            </div>

            <div className="ut-results-loading-title">
              Preparing UNTANGLE results
            </div>

            <p>
              Loading the simplified process sketch and validation report.
            </p>
          </div>
        </div>
      </main>
    );
  }

  if (error) {
    return (
      <main className="ut-results-page">
        <div className="ut-container">
          <div className="ut-results-error ut-fade-in">
            <div className="ut-error-icon">!</div>

            <div>
              <h3>Unable to load results</h3>
              <p>{error}</p>
              <div style={{ marginTop: "16px", display: "flex", gap: "10px" }}>
                <button
                  type="button"
                  className="ut-nav-btn ut-nav-btn-next"
                  onClick={onProcessAnother}
                >
                  Return to Home
                </button>
              </div>
            </div>
          </div>
        </div>
      </main>
    );
  }

  if (!results) {
    return null;
  }

  const audit = results.audit || {};
  const auditStatus = audit.status || audit.overall || "FAIL";
  const isAuditPass = auditStatus === "PASS";
  const isPartial = Boolean(audit.partial_output);

  const coverage = Number(
    audit.io_coverage_percent ?? audit.io_coverage ?? 0
  );

  const sourceCoverage = Number(
    audit.source_io_coverage_percent ?? coverage
  );
  const sketchUrl = getSketchUrl(jobId);
  const auditUrl = getAuditUrl(jobId);
  const graphUrl = getGraphUrl(jobId);

  return (
    <main className="ut-results-page">
      <div className="ut-results-grid-background" />

      <div className="ut-container ut-results-content">

        {/* HEADER */}
        <section className="ut-results-header ut-slide-up">
          <div>
            <div className="ut-results-eyebrow">
              <span className="ut-status-dot" />
              UNTANGLE • ANALYSIS COMPLETE
            </div>

            <h1>Processing Results</h1>

            <p>
              Customer P&amp;ID <span>→</span> Simplified Process Sketch
            </p>
          </div>

          <div className="ut-results-status">
            <span className="ut-status-check">{isAuditPass ? "✓" : "!"}</span>
            <div>
              <strong>{isAuditPass ? "VALIDATED" : isPartial ? "PARTIAL" : "REVIEW"}</strong>
              <small>{isAuditPass ? "All checks passed" : "Check audit findings"}</small>
            </div>
          </div>
        </section>

        {/* JOB SUMMARY */}
        <section className="ut-job-summary ut-card ut-slide-up">
          <div className="ut-job-item ut-job-id">
            <span>JOB IDENTIFIER</span>
            <strong>{jobId}</strong>
          </div>

          <div className="ut-job-divider" />

          <div className="ut-job-item">
            <span>VALIDATION</span>
            <strong className={isAuditPass ? "ut-value-success" : "ut-value-danger"}>
              {auditStatus}
            </strong>
          </div>

          <div className="ut-job-divider" />

          <div className="ut-job-item">
            <span>SOURCE IO COVERAGE</span>
            <strong>{sourceCoverage.toFixed(2)}%</strong>
          </div>
        </section>

        {/* MAIN VIEWERS */}
        <section className="ut-viewer-section ut-slide-up">

          {/* ORIGINAL P&ID */}
          <div className="ut-viewer-column ut-viewer-original">

            <div className="ut-panel-label">
              <span className="ut-panel-number">01</span>
              ORIGINAL CUSTOMER P&amp;ID
            </div>

            <div className="ut-viewer-description ut-original-pid-description">
              Complete source drawing with detected equipment,
              instruments, process lines and OCR information.
            </div>

            <PidViewer
              jobId={jobId}
              selectedOriginalId={selectedOriginalId}
              onSelectionChange={handleSelectOriginal}
            />

          </div>

          {/* SIMPLIFIED P&ID */}
          <div className="ut-viewer-column ut-viewer-simplified">

            <div className="ut-panel-label">
              <span className="ut-panel-number">02</span>
              SIMPLIFIED PROCESS SKETCH
            </div>

            <div className="ut-viewer-description">
              AI-generated process representation preserving
              equipment, instruments, connections and flow.
            </div>

            <SketchViewer
              sketchUrl={sketchUrl}
              mapping={results.mapping || {}}
              graph={results.graph || {}}
              graphSimple={results.graph_simple || {}}
              audit={results.audit || {}}
              selectedTag={selectedTag}
              onSelectTag={handleSelectTag}
              onSelectOriginal={setSelectedOriginalId}
            />

          </div>

        </section>

        {/* KPI CARDS */}
        <section className="ut-kpi-grid ut-slide-up">

          <div className="ut-kpi-card">
            <div className="ut-kpi-icon">IO</div>
            <div>
              <span>IO TAGS</span>
              <strong>{audit.io_total || 0}</strong>
              <small>Total identified in input list</small>
            </div>
          </div>

          <div className="ut-kpi-card ut-kpi-success">
            <div className="ut-kpi-icon">✓</div>
            <div>
              <span>TAGS FOUND</span>
              <strong>{audit.io_found || 0}</strong>
              <small>Successfully located</small>
            </div>
          </div>

          <div className="ut-kpi-card ut-kpi-danger">
            <div className="ut-kpi-icon">!</div>
            <div>
              <span>TAGS MISSING</span>
              <strong>{audit.io_missing || 0}</strong>
              <small>Requires attention</small>
            </div>
          </div>

          <div className="ut-kpi-card">
            <div className="ut-kpi-icon">EQ</div>
            <div>
              <span>EQUIPMENT</span>
              <strong>
                {audit.equipment_found || 0}
                <small className="ut-kpi-total">
                  / {audit.equipment_total || 0}
                </small>
              </strong>
              <small>Preserved in output</small>
            </div>
          </div>

        </section>

        {/* COVERAGE */}
        <section
          className={`ut-results-panel ut-slide-up ${
            coverageOpen ? "ut-coverage-open" : ""
          }`}
        >
          <button
            type="button"
            className="ut-coverage-header-button"
            onClick={() => setCoverageOpen((value) => !value)}
            aria-expanded={coverageOpen}
          >
            <div className="ut-panel-header">
              <div>
                <span className="ut-section-kicker">
                  VALIDATION METRIC
                </span>

                <h2>Source IO Tag Coverage</h2>
              </div>

              <div className="ut-coverage-header-right">
                <strong className="ut-coverage-value">
                  {sourceCoverage.toFixed(2)}%
                </strong>

                <span className="ut-coverage-chevron">
                  {coverageOpen ? "▲" : "▼"}
                </span>
              </div>
            </div>
          </button>

          <div
            className={`ut-coverage-content ${
              coverageOpen ? "open" : ""
            }`}
          >
            <div className="ut-coverage-inner">

              <div className="ut-coverage-track">
                <div
                  className="ut-coverage-fill"
                  style={{
                    width: `${Math.min(sourceCoverage, 100)}%`,
                  }}
                >
                  <span />
                </div>
              </div>

              <div className="ut-coverage-footer">
                <span>IO-list tags detected in the original P&amp;ID</span>

                <span>
                  {audit.source_io_found ?? audit.io_found ?? 0} / {audit.source_io_expected_total ?? audit.io_total ?? 0} tags
                </span>
              </div>

            </div>
          </div>
        </section>

        {/* TAG REPORT & INTERACTIVE TABLE */}
        <section className="ut-slide-up">
          <TagTable
            audit={audit}
            graph={results.graph || {}}
            graphSimple={results.graph_simple || {}}
            mapping={results.mapping || []}
            selectedTag={selectedTag}
            onSelectTag={handleSelectTag}
          />
        </section>

        {/* AUDIT */}
        <section className="ut-slide-up">
          <AuditReport audit={audit} />
        </section>

        {/* GRAPH SUMMARY */}
        <section
          className={`ut-results-panel ut-slide-up ${
            graphOpen ? "ut-graph-open" : ""
          }`}
        >
          <button
            type="button"
            className="ut-graph-header-button"
            onClick={() => setGraphOpen((value) => !value)}
            aria-expanded={graphOpen}
          >
            <div className="ut-panel-header">

              <div>
                <span className="ut-section-kicker">
                  TRACEABILITY
                </span>

                <h2>
                  Process Graph Summary
                </h2>
              </div>

              <span className="ut-graph-chevron">
                {graphOpen ? "▲" : "▼"}
              </span>

            </div>
          </button>

          <div
            className={`ut-graph-content ${
              graphOpen ? "open" : ""
            }`}
          >
            <div className="ut-graph-content-inner">

              <div className="ut-graph-grid">

                <div className="ut-graph-card">
                  <span>ORIGINAL NODES</span>
                  <strong>
                    {results.graph?.nodes?.length ?? 0}
                  </strong>
                </div>

                <div className="ut-graph-card">
                  <span>ORIGINAL CONNECTIONS</span>
                  <strong>
                    {results.graph?.edges?.length ?? 0}
                  </strong>
                </div>

                <div className="ut-graph-card">
                  <span>SIMPLIFIED NODES</span>
                  <strong>
                    {results.graph_simple?.nodes?.length ?? 0}
                  </strong>
                </div>

                <div className="ut-graph-card">
                  <span>TRACEABILITY MAPPINGS</span>
                  <strong>
                    {Object.keys(results.mapping?.nodes ?? {}).length +
                    Object.keys(results.mapping?.edges ?? {}).length}
                  </strong>
                </div>

              </div>

            </div>
          </div>
        </section>

        {/* DOWNLOAD RESULTS */}
        <section className="ut-download-section ut-slide-up">
          <div className="ut-download-heading">
            <span className="ut-section-kicker">EXPORT RESULTS</span>
            <h2>Download Your Results</h2>
            <p>Save the simplified sketch and IO tag report for documentation.</p>
          </div>

          <div className="ut-download-actions">
            <button
              type="button"
              className="ut-download-button ut-download-sketch"
              onClick={async () => {
                try {
                  const response = await fetch(sketchUrl);

                  if (!response.ok) {
                    throw new Error(`HTTP ${response.status}`);
                  }

                  const blob = await response.blob();
                  const objectUrl = URL.createObjectURL(blob);
                  const link = document.createElement("a");

                  link.href = objectUrl;
                  link.download = "UNTANGLE_Simplified_Sketch.svg";
                  document.body.appendChild(link);
                  link.click();
                  link.remove();

                  window.setTimeout(() => {
                    URL.revokeObjectURL(objectUrl);
                  }, 1000);
                } catch (error) {
                  console.error("Sketch download failed:", error);
                  alert(
                    "Sketch download failed. Check the backend and browser console."
                  );
                }
              }}
            >
              <span className="ut-download-icon">↓</span>
              <span>
                <strong>Download Simplified Sketch</strong>
                <small>SVG file</small>
              </span>
            </button>

            <button
              type="button"
              className="ut-download-button ut-download-tags"
              onClick={() => {
                const foundTagsList =
                  audit.found_tags || audit.found_io_tags || [];
                const missingTagsList =
                  audit.missing_tags || audit.missing_io_tags || [];
                const sourceMissingTagsList =
                  audit.source_missing_io_tags || [];

                const rows = [
                  ["Tag", "Status", "Category"],
                  ...foundTagsList.map((tag) => [
                    tag,
                    "Found",
                    "Detected/preserved",
                  ]),
                  ...missingTagsList
                    .filter((tag) => !foundTagsList.includes(tag))
                    .map((tag) => [
                      tag,
                      "Missing",
                      "Missing from simplified output",
                    ]),
                  ...sourceMissingTagsList
                    .filter(
                      (tag) =>
                        !foundTagsList.includes(tag) &&
                        !missingTagsList.includes(tag)
                    )
                    .map((tag) => [
                      tag,
                      "Missing",
                      "Missing from source P&ID",
                    ]),
                ];

                const csvCell = (value) =>
                  `"${String(value ?? "").replace(/"/g, '""')}"`;

                const csv = rows
                  .map((row) => row.map(csvCell).join(","))
                  .join("\r\n");

                const blob = new Blob(
                  ["\uFEFF", csv],
                  { type: "text/csv;charset=utf-8;" }
                );
                const url = URL.createObjectURL(blob);
                const link = document.createElement("a");

                link.href = url;
                link.download = "UNTANGLE_IO_Tag_List.csv";
                document.body.appendChild(link);
                link.click();
                link.remove();
                URL.revokeObjectURL(url);
              }}
            >
              <span className="ut-download-icon">↓</span>
              <span>
                <strong>Download IO Tag List</strong>
                <small>CSV file — opens in Excel</small>
              </span>
            </button>
            <button
              type="button"
              className="ut-download-button ut-download-tags"
              onClick={async () => {
                try {
                  const response = await fetch(auditUrl);
                  if (!response.ok) throw new Error(`HTTP ${response.status}`);
                  const blob = await response.blob();
                  const objectUrl = URL.createObjectURL(blob);
                  const link = document.createElement("a");
                  link.href = objectUrl;
                  link.download = "UNTANGLE_Audit_Report.json";
                  document.body.appendChild(link);
                  link.click();
                  link.remove();
                  window.setTimeout(() => URL.revokeObjectURL(objectUrl), 1000);
                } catch (err) {
                  console.error("Audit download failed:", err);
                  alert("Audit report download failed.");
                }
              }}
            >
              <span className="ut-download-icon">↓</span>
              <span>
                <strong>Download Audit Report</strong>
                <small>JSON validation report</small>
              </span>
            </button>

            <button
              type="button"
              className="ut-download-button ut-download-tags"
              onClick={async () => {
                try {
                  const response = await fetch(graphUrl);
                  if (!response.ok) throw new Error(`HTTP ${response.status}`);
                  const blob = await response.blob();
                  const objectUrl = URL.createObjectURL(blob);
                  const link = document.createElement("a");
                  link.href = objectUrl;
                  link.download = "UNTANGLE_Process_Graph.json";
                  document.body.appendChild(link);
                  link.click();
                  link.remove();
                  window.setTimeout(() => URL.revokeObjectURL(objectUrl), 1000);
                } catch (err) {
                  console.error("Graph download failed:", err);
                  alert("Process graph download failed.");
                }
              }}
            >
              <span className="ut-download-icon">↓</span>
              <span>
                <strong>Download Process Graph</strong>
                <small>Topology JSON</small>
              </span>
            </button>
          </div>
        </section>

        {/* FOOTER ACTION */}
        <section className="ut-results-footer ut-slide-up">
          <div>
            <div className="ut-footer-title">
              {isAuditPass
                ? "UNTANGLE analysis completed successfully."
                : "UNTANGLE analysis completed with engineering findings."}
            </div>

            <div className="ut-footer-description">
              Review the validation report and traceability before using
              the simplified process sketch.
            </div>
          </div>

          <div style={{ display: "flex", alignItems: "center", gap: "12px", flexWrap: "wrap" }}>
            {onNavigate && (
              <button
                type="button"
                className="ut-nav-btn"
                style={{ padding: "10px 18px" }}
                onClick={() => onNavigate("pid")}
              >
                <span>←</span>
                <span>Previous: P&amp;ID Analysis</span>
              </button>
            )}

            <button
              className="ut-process-again"
              onClick={onProcessAnother}
            >
              <span>Process Another P&amp;ID</span>
              <strong>→</strong>
            </button>
          </div>
        </section>

      </div>
    </main>
  );
}
