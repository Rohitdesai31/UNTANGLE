import React, { useState } from "react";

import "../styles/audit-report.css";

function CheckRow({ label, value }) {
  return (
    <div className="ut-audit-check">
      <div className="ut-audit-check-label">
        <span
          className={
            value
              ? "ut-check-dot pass"
              : "ut-check-dot fail"
          }
        />

        {label}
      </div>

      <span
        className={
          value
            ? "ut-audit-badge pass"
            : "ut-audit-badge fail"
        }
      >
        {value ? "PASS" : "FAIL"}
      </span>
    </div>
  );
}

export default function AuditReport({ audit }) {
  const [auditOpen, setAuditOpen] = useState(false);

  if (!audit) {
    return null;
  }

  const overallStatus = audit.status || audit.overall || "FAIL";

  const overallPass = overallStatus === "PASS";

  const checks = audit.validation_checks || {
    all_required_equipment_preserved:
      (audit.equipment_missing ?? 0) === 0,
    all_found_io_tags_preserved:
      (audit.io_missing ?? 0) === 0,
    missing_io_tags_reported:
      Array.isArray(audit.missing_io_tags),
    process_connections_preserved:
      audit.connections === "PASS",
    flow_direction_preserved:
      audit.flow_direction === "PASS",
    simplified_graph_valid:
      audit.source_graph_validation?.valid === true,
  };

  const passedChecks =
    Object.values(checks).filter(Boolean).length;

  const totalChecks = Object.keys(checks).length;

  return (
    <div className="ut-audit-panel">

      {/* FULL CLICKABLE HEADER */}
      <button
        type="button"
        className="ut-audit-header-button"
        onClick={() =>
          setAuditOpen((value) => !value)
        }
        aria-expanded={auditOpen}
      >
        <div className="ut-audit-header">

          <div className="ut-audit-header-main">

            <span className="ut-section-kicker">
              ENGINEERING VALIDATION
            </span>

            <h2>
              Validation & Audit Report
            </h2>

          </div>

          <div className="ut-audit-header-right">

            <div
              className={
                overallPass
                  ? "ut-audit-overall pass"
                  : "ut-audit-overall fail"
              }
            >
              <span>
                {overallPass ? "✓" : "!"}
              </span>

              <div>
                <strong>
                  {overallStatus}
                </strong>

                <small>
                  {passedChecks}/{totalChecks} checks passed
                </small>
              </div>
            </div>

            <span className="ut-audit-chevron">
              {auditOpen ? "▲" : "▼"}
            </span>

          </div>

        </div>
      </button>

      {/* COLLAPSIBLE CONTENT */}
      <div
        className={`ut-audit-content ${auditOpen ? "open" : ""
          }`}
      >
        <div className="ut-audit-content-inner">

          {/* VALIDATION CHECKS */}
          <div className="ut-audit-checks">

            <CheckRow
              label="Required equipment preserved"
              value={
                checks.all_required_equipment_preserved
              }
            />

            <CheckRow
              label="Found IO tags preserved"
              value={
                checks.all_found_io_tags_preserved
              }
            />

            <CheckRow
              label="Missing IO tags reported"
              value={
                checks.missing_io_tags_reported
              }
            />

            <CheckRow
              label="Process connections preserved"
              value={
                checks.process_connections_preserved
              }
            />

            <CheckRow
              label="Flow direction preserved"
              value={
                checks.flow_direction_preserved
              }
            />

            <CheckRow
              label="Simplified graph valid"
              value={
                checks.simplified_graph_valid
              }
            />

          </div>

          {/* AUDIT SUMMARY */}
          <div className="ut-audit-bottom">

            <div className="ut-audit-stat">
              <span>EQUIPMENT</span>

              <strong>
                {audit.equipment_found || 0}

                <small>
                  {" "}
                  / {audit.equipment_total || 0}
                </small>
              </strong>

              <em>
                Preserved
              </em>
            </div>

            <div className="ut-audit-stat">
              <span>CONNECTIONS</span>

              <strong>
                {audit.connections === "PASS" ||
                  audit.connections_valid === true
                  ? "VALID"
                  : "INVALID"}
              </strong>

              <em>
                Topology integrity
              </em>
            </div>

            <div className="ut-audit-stat">
              <span>FLOW DIRECTION</span>

              <strong>
                {audit.flow_direction === "PASS" ||
                  audit.flow_valid === true
                  ? "VALID"
                  : "INVALID"}
              </strong>

              <em>
                Process direction
              </em>
            </div>

          </div>

          {(audit.unresolved_process_connections?.length > 0 ||
            audit.source_graph_validation?.warnings?.length > 0 ||
            audit.extra_tags?.length > 0 ||
            audit.duplicate_io_tags?.length > 0) && (
              <div style={{ marginTop: "16px", padding: "12px 14px", borderRadius: "10px", background: "rgba(245, 158, 11, 0.08)", border: "1px solid rgba(245, 158, 11, 0.25)", fontSize: "12px", color: "#fde68a" }}>
                <strong style={{ display: "block", marginBottom: "6px", color: "#fbbf24" }}>
                  Engineering Findings &amp; Manual Verification
                </strong>
                {audit.unresolved_process_connections?.length > 0 && (
                  <div>
                    Unresolved process lines ({audit.unresolved_process_connections.length}):{" "}
                    {audit.unresolved_process_connections.map((u) => u.line_id).join(", ")}
                  </div>
                )}
                {audit.extra_tags?.length > 0 && (
                  <div>
                    Extra tags detected in P&amp;ID (not in IO list): {audit.extra_tags.join(", ")}
                  </div>
                )}
                {audit.duplicate_io_tags?.length > 0 && (
                  <div>
                    Duplicate tags in IO list: {audit.duplicate_io_tags.join(", ")}
                  </div>
                )}
                {audit.source_graph_validation?.warnings?.length > 0 && (
                  <div>
                    Topology warnings: {audit.source_graph_validation.warnings.length} item(s)
                  </div>
                )}
              </div>
            )}

        </div>
      </div>

    </div>
  );
}