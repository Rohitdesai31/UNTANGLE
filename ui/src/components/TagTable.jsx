import React, { useEffect, useMemo, useRef, useState } from "react";
import "../styles/tag-table.css";

const EMPTY_OBJ = {};
const EMPTY_ARR = [];

export default function TagTable({
  audit = EMPTY_OBJ,
  graph = EMPTY_OBJ,
  graphSimple = EMPTY_OBJ,
  mapping = EMPTY_ARR,
  selectedTag = null,
  onSelectTag,
}) {
  const [reportOpen, setReportOpen] = useState(true);
  const [filterType, setFilterType] = useState("all"); // 'all', 'equipment', 'instrument', 'missing'
  const [searchTerm, setSearchTerm] = useState("");
  const selectedRowRef = useRef(null);

  // Scroll selected row into view when selection changes
  useEffect(() => {
    if (selectedTag && selectedRowRef.current) {
      selectedRowRef.current.scrollIntoView({
        behavior: "smooth",
        block: "nearest",
      });
    }
  }, [selectedTag]);

  const foundTags = audit?.found_tags || audit?.found_io_tags || [];
  const missingTags = audit?.missing_tags || audit?.missing_io_tags || [];
  const sourceMissingTags = audit?.source_missing_io_tags || [];

  const coverage = Number(audit?.io_coverage_percent ?? audit?.io_coverage ?? 0);
  const sourceCoverage = Number(audit?.source_io_coverage_percent ?? coverage);
  const sourceFound = audit?.source_io_found ?? audit?.io_found ?? 0;
  const sourceExpected = audit?.source_io_expected_total ?? audit?.io_total ?? 0;

  // Build unified items list from graph_simple, graph, mapping, and audit
  const tableRows = useMemo(() => {
    const rowMap = new Map();

    const simpleNodes = graphSimple?.nodes || [];
    const origNodes = graph?.nodes || [];
    const simpleEdges = graphSimple?.edges || [];
    const origEdges = graph?.edges || [];

    // Helper to find connections
    function getConnections(nodeId, tag) {
      const allEdges = simpleEdges.length > 0 ? simpleEdges : origEdges;
      const conns = [];
      allEdges.forEach((e) => {
        if (e.source === nodeId || e.source === tag) {
          const tgt = simpleNodes.find((n) => n.id === e.target || n.tag === e.target);
          conns.push(`→ ${tgt?.tag || e.target}`);
        } else if (e.target === nodeId || e.target === tag) {
          const src = simpleNodes.find((n) => n.id === e.source || n.tag === e.source);
          conns.push(`← ${src?.tag || e.source}`);
        }
      });
      return conns.length > 0 ? conns.slice(0, 2).join(", ") : "—";
    }

    // 1. Add from graph_simple
    simpleNodes.forEach((node) => {
      const tag = node.tag || node.id;
      if (!tag) return;

      const type = (node.type || node.node_type || "equipment").toLowerCase();
      const isInst =
        type.includes("instrument") ||
        type.includes("transmitter") ||
        type.includes("indicator") ||
        type.includes("controller") ||
        type.includes("sensor") ||
        type.includes("switch") ||
        type.includes("analyzer");

      rowMap.set(tag, {
        tag,
        id: node.id,
        type: node.type || node.node_type || "equipment",
        category: isInst ? "Instrument" : "Equipment",
        ioType: node.io_type || (node.is_io ? "IO Element" : "—"),
        loopDesc: [node.loop, node.description].filter(Boolean).join(" • ") || "—",
        connections: getConnections(node.id, tag),
        status: missingTags.includes(tag) ? "Missing" : "Preserved",
        statusClass: missingTags.includes(tag) ? "is-missing" : "is-pass",
      });
    });

    // 2. Add from graph (if not already added)
    origNodes.forEach((node) => {
      const tag = node.tag || node.id;
      if (!tag || rowMap.has(tag)) return;

      const type = (node.type || node.node_type || "equipment").toLowerCase();
      const isInst =
        type.includes("instrument") ||
        type.includes("transmitter") ||
        type.includes("indicator") ||
        type.includes("controller") ||
        type.includes("sensor") ||
        type.includes("switch") ||
        type.includes("analyzer");

      rowMap.set(tag, {
        tag,
        id: node.id,
        type: node.type || node.node_type || "equipment",
        category: isInst ? "Instrument" : "Equipment",
        ioType: node.io_type || (node.is_io ? "IO Element" : "—"),
        loopDesc: [node.loop, node.description].filter(Boolean).join(" • ") || "—",
        connections: getConnections(node.id, tag),
        status: "Source Only",
        statusClass: "is-warning",
      });
    });

    // 3. Add any audit tags not in graph
    foundTags.forEach((tag) => {
      if (!rowMap.has(tag)) {
        rowMap.set(tag, {
          tag,
          id: tag,
          type: "IO Tag",
          category: "Instrument",
          ioType: "IO Element",
          loopDesc: "—",
          connections: "—",
          status: "Preserved",
          statusClass: "is-pass",
        });
      }
    });

    missingTags.forEach((tag) => {
      if (!rowMap.has(tag)) {
        rowMap.set(tag, {
          tag,
          id: tag,
          type: "IO Tag",
          category: "Instrument",
          ioType: "IO Element",
          loopDesc: "—",
          connections: "—",
          status: "Missing from Output",
          statusClass: "is-missing",
        });
      }
    });

    sourceMissingTags.forEach((tag) => {
      if (!rowMap.has(tag)) {
        rowMap.set(tag, {
          tag,
          id: tag,
          type: "IO Tag",
          category: "Instrument",
          ioType: "IO Element",
          loopDesc: "—",
          connections: "—",
          status: "Missing from Source",
          statusClass: "is-warning",
        });
      }
    });

    return Array.from(rowMap.values());
  }, [graphSimple, graph, audit, foundTags, missingTags, sourceMissingTags]);

  // Filtered rows
  const filteredRows = useMemo(() => {
    return tableRows.filter((row) => {
      // Type filter
      if (filterType === "equipment" && row.category !== "Equipment") return false;
      if (filterType === "instrument" && row.category !== "Instrument") return false;
      if (filterType === "missing" && !row.statusClass.includes("missing")) return false;

      // Search term
      if (searchTerm) {
        const query = searchTerm.toLowerCase();
        return (
          row.tag.toLowerCase().includes(query) ||
          row.type.toLowerCase().includes(query) ||
          row.ioType.toLowerCase().includes(query) ||
          row.loopDesc.toLowerCase().includes(query)
        );
      }
      return true;
    });
  }, [tableRows, filterType, searchTerm]);

  function handleRowClick(tag) {
    if (onSelectTag) {
      if (selectedTag === tag) {
        onSelectTag(null); // Toggle off
      } else {
        onSelectTag(tag);
      }
    }
  }

  return (
    <div className="ut-tag-panel">
      {/* CLICKABLE HEADER */}
      <button
        type="button"
        className="ut-tag-header-button"
        onClick={() => setReportOpen((v) => !v)}
        aria-expanded={reportOpen}
      >
        <div className="ut-tag-header">
          <div className="ut-tag-header-main">
            <span className="ut-section-kicker">TRACEABILITY &amp; VALIDATION</span>
            <h2>Equipment &amp; Instrument Traceability Table</h2>
          </div>

          <div className="ut-tag-header-right">
            <div className="ut-tag-summary">
              <strong>{sourceFound}</strong>
              <span>of {sourceExpected} found in source</span>
            </div>

            <span className="ut-tag-chevron">{reportOpen ? "▲" : "▼"}</span>
          </div>
        </div>
      </button>

      {/* DROPDOWN CONTENT */}
      <div className={`ut-tag-content ${reportOpen ? "open" : ""}`}>
        <div className="ut-tag-content-inner">
          {/* METRICS */}
          <div className="ut-tag-metrics">
            <div>
              <span>SOURCE IO EXPECTED</span>
              <strong>{sourceExpected}</strong>
            </div>

            <div className="ut-tag-success">
              <span>DETECTED IN SOURCE</span>
              <strong>{sourceFound}</strong>
            </div>

            <div className="ut-tag-danger">
              <span>MISSING FROM SOURCE</span>
              <strong>{audit?.source_io_missing ?? sourceMissingTags.length}</strong>
            </div>

            <div>
              <span>SOURCE IO COVERAGE</span>
              <strong>{sourceCoverage.toFixed(2)}%</strong>
            </div>
          </div>

          {/* TABLE CONTROLS */}
          <div className="ut-table-controls">
            <div className="ut-table-filter-group">
              <button
                type="button"
                className={`ut-table-filter-btn ${filterType === "all" ? "is-active" : ""}`}
                onClick={() => setFilterType("all")}
              >
                All ({tableRows.length})
              </button>
              <button
                type="button"
                className={`ut-table-filter-btn ${filterType === "equipment" ? "is-active" : ""}`}
                onClick={() => setFilterType("equipment")}
              >
                Equipment
              </button>
              <button
                type="button"
                className={`ut-table-filter-btn ${filterType === "instrument" ? "is-active" : ""}`}
                onClick={() => setFilterType("instrument")}
              >
                Instruments
              </button>
              <button
                type="button"
                className={`ut-table-filter-btn ${filterType === "missing" ? "is-active" : ""}`}
                onClick={() => setFilterType("missing")}
              >
                Missing ({missingTags.length + sourceMissingTags.length})
              </button>
            </div>

            <div className="ut-table-search-box">
              <input
                type="text"
                placeholder="Filter by tag, type, or loop..."
                value={searchTerm}
                onChange={(e) => setSearchTerm(e.target.value)}
                className="ut-table-search-input"
              />
              {selectedTag && onSelectTag && (
                <button
                  type="button"
                  className="ut-table-clear-sel"
                  onClick={() => onSelectTag(null)}
                  title="Clear active selection"
                >
                  Clear Selection ✕
                </button>
              )}
            </div>
          </div>

          {/* INTERACTIVE TABLE */}
          <div className="ut-table-wrapper">
            <table className="ut-interactive-table" role="table">
              <thead>
                <tr>
                  <th>Tag ID</th>
                  <th>Type / Class</th>
                  <th>Category</th>
                  <th>IO Type</th>
                  <th>Loop / Description</th>
                  <th>Connections</th>
                  <th>Validation Status</th>
                </tr>
              </thead>
              <tbody>
                {filteredRows.length > 0 ? (
                  filteredRows.map((row) => {
                    const isSelected = selectedTag === row.tag;
                    return (
                      <tr
                        key={row.tag}
                        ref={isSelected ? selectedRowRef : null}
                        className={`ut-table-row ${isSelected ? "is-selected" : ""}`}
                        onClick={() => handleRowClick(row.tag)}
                        title={`Click to highlight ${row.tag} in sketch`}
                      >
                        <td className="ut-cell-tag">
                          <span className="ut-row-select-dot" />
                          <strong>{row.tag}</strong>
                        </td>
                        <td className="ut-cell-type">{row.type}</td>
                        <td>
                          <span
                            className={`ut-cat-badge ${
                              row.category === "Equipment" ? "is-eq" : "is-inst"
                            }`}
                          >
                            {row.category}
                          </span>
                        </td>
                        <td>{row.ioType}</td>
                        <td className="ut-cell-desc">{row.loopDesc}</td>
                        <td className="ut-cell-conn">{row.connections}</td>
                        <td>
                          <span className={`ut-status-pill ${row.statusClass}`}>
                            {row.status}
                          </span>
                        </td>
                      </tr>
                    );
                  })
                ) : (
                  <tr>
                    <td colSpan={7} className="ut-table-empty">
                      No tags matched your filter criteria.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>

          {/* CHIP SECTION */}
          <div className="ut-tag-columns">
            {/* FOUND IN SIMPLIFIED OUTPUT */}
            <div className="ut-tag-group">
              <div className="ut-tag-group-title ut-found-title">
                <span />
                Preserved IO Tags
                <strong>{foundTags.length}</strong>
              </div>

              <div className="ut-tag-list">
                {foundTags.length > 0 ? (
                  foundTags.map((tag) => (
                    <button
                      type="button"
                      className={`ut-tag-chip ut-tag-chip-found ${
                        selectedTag === tag ? "is-selected" : ""
                      }`}
                      key={tag}
                      onClick={() => handleRowClick(tag)}
                      title={`Click to highlight ${tag} in sketch`}
                    >
                      <span>✓</span>
                      {tag}
                    </button>
                  ))
                ) : (
                  <div className="ut-tag-empty">No preserved IO tags reported.</div>
                )}
              </div>
            </div>

            {/* LOST DURING SIMPLIFICATION */}
            <div className="ut-tag-group">
              <div className="ut-tag-group-title ut-missing-title">
                <span />
                Missing from Simplified Output
                <strong>{missingTags.length}</strong>
              </div>

              <div className="ut-tag-list">
                {missingTags.length > 0 ? (
                  missingTags.map((tag) => (
                    <button
                      type="button"
                      className={`ut-tag-chip ut-tag-chip-missing ${
                        selectedTag === tag ? "is-selected" : ""
                      }`}
                      key={tag}
                      onClick={() => handleRowClick(tag)}
                      title={`Click to highlight ${tag} in sketch`}
                    >
                      <span className="ut-tag-warning-icon">!</span>
                      <span className="ut-tag-warning-text">{tag}</span>
                    </button>
                  ))
                ) : (
                  <div className="ut-tag-empty ut-tag-empty-success">
                    ✓ No tags lost during simplification.
                  </div>
                )}
              </div>
            </div>
          </div>

          {/* MISSING FROM SOURCE */}
          {sourceMissingTags.length > 0 && (
            <div className="ut-tag-source-missing">
              <div className="ut-tag-group-title ut-missing-title">
                <span />
                Missing from Source P&amp;ID
                <strong>{sourceMissingTags.length}</strong>
              </div>
              <p>
                These IO-list tags were not detected in the original P&amp;ID.
              </p>
              <div className="ut-tag-list">
                {sourceMissingTags.map((tag) => (
                  <button
                    type="button"
                    className={`ut-tag-chip ut-tag-chip-missing ${
                      selectedTag === tag ? "is-selected" : ""
                    }`}
                    key={tag}
                    onClick={() => handleRowClick(tag)}
                  >
                    <span>!</span>
                    {tag}
                  </button>
                ))}
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
