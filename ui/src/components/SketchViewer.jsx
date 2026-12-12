import React, {
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
} from "react";

import "../styles/sketch-viewer.css";

const EMPTY_MAPPING = [];
const EMPTY_OBJ = {};
const EMPTY_ARR = [];

/**
 * Safely parse and sanitize SVG content.
 * Strips untrusted scripts, inline javascript: handlers, and on* attributes.
 */
function sanitizeAndParseSvg(rawSvg) {
  if (!rawSvg || typeof rawSvg !== "string") {
    throw new Error("No SVG content provided.");
  }

  const parser = new DOMParser();
  const doc = parser.parseFromString(rawSvg, "image/svg+xml");

  const parserError = doc.querySelector("parsererror");
  if (parserError) {
    throw new Error("Invalid SVG format: " + parserError.textContent);
  }

  // Remove all <script> elements
  const scriptTags = doc.querySelectorAll("script");
  scriptTags.forEach((s) => s.remove());

  // Remove dangerous attributes
  const allElements = doc.querySelectorAll("*");
  allElements.forEach((el) => {
    Array.from(el.attributes).forEach((attr) => {
      const name = attr.name.toLowerCase();
      const val = (attr.value || "").toLowerCase().trim();
      if (
        name.startsWith("on") ||
        val.startsWith("javascript:") ||
        val.startsWith("data:text/html")
      ) {
        el.removeAttribute(attr.name);
      }
    });
  });

  const svg = doc.querySelector("svg");
  if (!svg) {
    throw new Error("Generated sketch does not contain a valid SVG element.");
  }

  svg.removeAttribute("width");
  svg.removeAttribute("height");
  svg.style.width = "100%";
  svg.style.height = "auto";
  svg.style.display = "block";
  svg.style.maxWidth = "none";

  return svg;
}

export default function SketchViewer({
  sketchUrl,
  mapping = EMPTY_MAPPING,
  graph = EMPTY_OBJ,
  graphSimple = EMPTY_OBJ,
  audit = EMPTY_OBJ,
  selectedTag = null,
  onSelectTag,
  onSelectOriginal,
}) {
  const containerRef = useRef(null);
  const elementsByTagRef = useRef(new Map());

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [zoom, setZoom] = useState(1);
  const [svgReady, setSvgReady] = useState(0);

  // Helper to normalize mapping (can be object or array)
  const normalizedMapping = useMemo(() => {
    if (!mapping) return [];
    if (Array.isArray(mapping)) return mapping;
    // Object form: { nodes: { [tag]: { original_id, ... } } }
    if (mapping.nodes && typeof mapping.nodes === "object") {
      return Object.entries(mapping.nodes).map(([tag, data]) => ({
        tag,
        simplified_id: tag,
        original_id: data.original_id,
        ...data,
      }));
    }
    return [];
  }, [mapping]);

  // Build lookup of known tags from graph_simple, graph, mapping, and audit
  const knownTagsSet = useMemo(() => {
    const set = new Set();
    const simpleNodes = graphSimple?.nodes || [];
    simpleNodes.forEach((n) => {
      if (n.tag) set.add(n.tag.trim());
      if (n.id) set.add(n.id.trim());
    });
    const origNodes = graph?.nodes || [];
    origNodes.forEach((n) => {
      if (n.tag) set.add(n.tag.trim());
      if (n.id) set.add(n.id.trim());
    });
    normalizedMapping.forEach((m) => {
      if (m.tag) set.add(m.tag.trim());
      if (m.simplified_id) set.add(m.simplified_id.trim());
    });
    const foundTags = audit?.found_tags || audit?.found_io_tags || [];
    foundTags.forEach((t) => set.add(String(t).trim()));
    const missingTags = audit?.missing_tags || audit?.missing_io_tags || [];
    missingTags.forEach((t) => set.add(String(t).trim()));

    return set;
  }, [graphSimple, graph, normalizedMapping, audit]);

  // Details for currently selected tag
  const selectedDetails = useMemo(() => {
    if (!selectedTag) return null;

    const simpleNodes = graphSimple?.nodes || [];
    const origNodes = graph?.nodes || [];
    const simpleEdges = graphSimple?.edges || [];
    const origEdges = graph?.edges || [];

    // Find in simplified graph
    const simpleNode = simpleNodes.find(
      (n) => n.tag === selectedTag || n.id === selectedTag
    );

    // Find mapping
    const mapItem = normalizedMapping.find(
      (m) =>
        m.tag === selectedTag ||
        m.simplified_id === selectedTag ||
        (simpleNode && (m.simplified_id === simpleNode.id || m.original_id === simpleNode.id))
    );

    // Find in original graph
    const origId = mapItem?.original_id || simpleNode?.id;
    const origNode = origNodes.find(
      (n) =>
        n.id === origId ||
        n.tag === selectedTag ||
        n.id === selectedTag
    );

    // Determine type / class
    const nodeType =
      simpleNode?.type ||
      simpleNode?.node_type ||
      origNode?.node_type ||
      origNode?.type ||
      mapItem?.type ||
      "Equipment";

    // Associated IO Information
    const ioType =
      simpleNode?.io_type ||
      origNode?.io_type ||
      (simpleNode?.is_io || origNode?.is_io ? "IO Element" : null);

    const isIo = Boolean(simpleNode?.is_io ?? origNode?.is_io);
    const loop = simpleNode?.loop || origNode?.loop || null;
    const description = simpleNode?.description || origNode?.description || null;
    const preservationReasons =
      simpleNode?.preservation_reasons || origNode?.preservation_reasons || null;

    // Connection details
    const activeNodeId = simpleNode?.id || selectedTag;
    const activeOrigId = origNode?.id;

    const incoming = [];
    const outgoing = [];

    const allEdges = simpleEdges.length > 0 ? simpleEdges : origEdges;
    allEdges.forEach((e) => {
      const src = e.source;
      const tgt = e.target;
      const matchesTgt =
        tgt === activeNodeId ||
        tgt === selectedTag ||
        (activeOrigId && tgt === activeOrigId);

      const matchesSrc =
        src === activeNodeId ||
        src === selectedTag ||
        (activeOrigId && src === activeOrigId);

      if (matchesTgt) {
        // Resolve source name
        const srcNode =
          simpleNodes.find((n) => n.id === src || n.tag === src) ||
          origNodes.find((n) => n.id === src || n.tag === src);
        incoming.push({
          from: srcNode?.tag || src,
          relation: e.relation || e.line_type || "process_flow",
          lineId: e.line_id || null,
          direction: e.flow_direction || null,
        });
      }

      if (matchesSrc) {
        // Resolve target name
        const tgtNode =
          simpleNodes.find((n) => n.id === tgt || n.tag === tgt) ||
          origNodes.find((n) => n.id === tgt || n.tag === tgt);
        outgoing.push({
          to: tgtNode?.tag || tgt,
          relation: e.relation || e.line_type || "process_flow",
          lineId: e.line_id || null,
          direction: e.flow_direction || null,
        });
      }
    });

    // Coordinates
    const layout = simpleNode?.layout || null;
    const bbox = simpleNode?.bbox || origNode?.bbox || null;
    const page = simpleNode?.page || origNode?.page || null;

    // Validation Status
    const foundTags = audit?.found_tags || audit?.found_io_tags || [];
    const missingTags = audit?.missing_tags || audit?.missing_io_tags || [];
    const sourceMissingTags = audit?.source_missing_io_tags || [];

    let status = "Found / Preserved";
    let statusClass = "is-pass";

    if (missingTags.includes(selectedTag)) {
      status = "Missing from Simplified Output";
      statusClass = "is-missing";
    } else if (sourceMissingTags.includes(selectedTag)) {
      status = "Missing from Source P&ID";
      statusClass = "is-warning";
    } else if (foundTags.includes(selectedTag) || simpleNode) {
      status = "Preserved & Validated";
      statusClass = "is-pass";
    }

    return {
      tag: selectedTag,
      id: simpleNode?.id || origNode?.id || selectedTag,
      type: nodeType,
      ioType,
      isIo,
      loop,
      description,
      preservationReasons,
      incoming,
      outgoing,
      layout,
      bbox,
      page,
      status,
      statusClass,
      confidence: simpleNode?.confidence ?? origNode?.confidence ?? null,
    };
  }, [selectedTag, graphSimple, graph, normalizedMapping, audit]);

  // Load and sanitize SVG
  useEffect(() => {
    let active = true;

    async function loadSvg() {
      try {
        setLoading(true);
        setError("");

        const response = await fetch(sketchUrl);
        if (!response.ok) {
          throw new Error(`Unable to load simplified sketch (HTTP ${response.status}).`);
        }

        const svgText = await response.text();
        if (!active || !containerRef.current) return;

        const sanitizedSvg = sanitizeAndParseSvg(svgText);

        containerRef.current.innerHTML = "";
        containerRef.current.appendChild(sanitizedSvg);

        // Bind interactive elements
        const elementsByTag = new Map();

        // 1. Groups with data-tag or id="node-..."
        const dataTagElements = containerRef.current.querySelectorAll("[data-tag]");
        dataTagElements.forEach((el) => {
          const tag = el.getAttribute("data-tag")?.trim();
          if (tag) {
            if (!elementsByTag.has(tag)) elementsByTag.set(tag, []);
            elementsByTag.get(tag).push(el);
          }
        });

        // 2. Elements with id="SIMPLE-..."
        const simpleElements = containerRef.current.querySelectorAll('[id^="SIMPLE-"]');
        simpleElements.forEach((el) => {
          const simpleId = el.getAttribute("id");
          // Find mapping or tag
          const mappingItem = normalizedMapping.find(
            (item) => item.simplified_id === simpleId
          );
          const simpleNode = (graphSimple?.nodes || []).find(
            (n) => n.id === simpleId
          );
          const tag = mappingItem?.tag || simpleNode?.tag || simpleId;
          if (tag) {
            if (!elementsByTag.has(tag)) elementsByTag.set(tag, []);
            elementsByTag.get(tag).push(el);
            // Also store under simpleId if different
            if (simpleId !== tag) {
              if (!elementsByTag.has(simpleId)) elementsByTag.set(simpleId, []);
              elementsByTag.get(simpleId).push(el);
            }
          }
        });

        // 3. Scan <text> nodes matching known tags
        const allTextNodes = containerRef.current.querySelectorAll("text");
        allTextNodes.forEach((textEl) => {
          const content = textEl.textContent?.trim();
          if (content && knownTagsSet.has(content)) {
            // Found a matching tag text element
            if (!elementsByTag.has(content)) elementsByTag.set(content, []);
            elementsByTag.get(content).push(textEl);

            // Also associate the parent group or adjacent shape if available
            const parent = textEl.parentElement;
            if (parent && parent.tagName.toLowerCase() === "g") {
              elementsByTag.get(content).push(parent);
            }
          }
        });

        // Attach click listeners to all bound elements
        elementsByTag.forEach((elements, tag) => {
          elements.forEach((element) => {
            element.style.cursor = "pointer";
            element.style.transition = "filter 180ms ease, opacity 180ms ease";

            element.addEventListener("click", (evt) => {
              evt.stopPropagation();
              handleElementClick(tag);
            });

            element.addEventListener("mouseenter", () => {
              if (!element.classList.contains("is-selected")) {
                element.style.filter = "drop-shadow(0 0 8px rgba(34, 211, 238, 0.85))";
              }
            });

            element.addEventListener("mouseleave", () => {
              if (!element.classList.contains("is-selected")) {
                element.style.filter = "";
              }
            });
          });
        });

        elementsByTagRef.current = elementsByTag;
        setSvgReady((v) => v + 1);
      } catch (err) {
        if (active) {
          setError(
            err instanceof Error ? err.message : "Unable to load simplified sketch."
          );
        }
      } finally {
        if (active) setLoading(false);
      }
    }

    if (sketchUrl) {
      loadSvg();
    }

    return () => {
      active = false;
      if (containerRef.current) {
        containerRef.current.innerHTML = "";
      }
    };
  }, [sketchUrl, normalizedMapping, graphSimple, knownTagsSet]);

  // Click handler
  const handleElementClick = useCallback(
    (tag) => {
      if (onSelectTag) {
        onSelectTag(tag);
      }

      // Also trigger onSelectOriginal if mapping exists
      if (onSelectOriginal) {
        const item = normalizedMapping.find(
          (m) => m.tag === tag || m.simplified_id === tag
        );
        if (item?.original_id) {
          onSelectOriginal(item.original_id);
        }
      }
    },
    [onSelectTag, onSelectOriginal, normalizedMapping]
  );

  // Update SVG highlight when selectedTag changes
  useEffect(() => {
    if (!containerRef.current) return;

    // Clear previous highlight
    const allSelected = containerRef.current.querySelectorAll(".is-selected, [data-selected='true']");
    allSelected.forEach((el) => {
      el.classList.remove("is-selected");
      el.removeAttribute("data-selected");
      el.style.filter = "";
      el.style.stroke = "";
      el.style.strokeWidth = "";
      const shapes = el.querySelectorAll ? el.querySelectorAll("rect, circle, path") : [];
      shapes.forEach((shape) => {
        shape.style.stroke = "";
        shape.style.strokeWidth = "";
      });
    });

    if (!selectedTag) return;

    const elements = elementsByTagRef.current.get(selectedTag) || [];

    // Also fallback query directly in container
    if (elements.length === 0) {
      const direct = containerRef.current.querySelectorAll(
        `[data-tag="${selectedTag}"], #${selectedTag}`
      );
      direct.forEach((el) => elements.push(el));
    }

    elements.forEach((el) => {
      el.classList.add("is-selected");
      el.setAttribute("data-selected", "true");
      el.style.filter =
        "drop-shadow(0 0 10px rgba(6, 182, 212, 0.95)) drop-shadow(0 0 16px rgba(59, 130, 246, 0.75))";

      // If it's a shape, highlight its stroke
      const shapes = el.querySelectorAll ? el.querySelectorAll("rect, circle, path") : [];
      shapes.forEach((shape) => {
        shape.style.stroke = "#06b6d4";
        shape.style.strokeWidth = "3.5px";
      });
      if (["rect", "circle", "path"].includes(el.tagName?.toLowerCase())) {
        el.style.stroke = "#06b6d4";
        el.style.strokeWidth = "3.5px";
      }
    });
  }, [selectedTag, svgReady]);

  function zoomIn() {
    setZoom((v) => Math.min(2.5, Number((v + 0.1).toFixed(1))));
  }

  function zoomOut() {
    setZoom((v) => Math.max(0.5, Number((v - 0.1).toFixed(1))));
  }

  function resetZoom() {
    setZoom(1);
  }

  function handleClearSelection() {
    if (onSelectTag) onSelectTag(null);
  }

  return (
    <div className="ut-sketch-card">
      {/* HEADER */}
      <div className="ut-sketch-header">
        <div>
          <div className="ut-sketch-title">Simplified Process Sketch</div>
          <div className="ut-sketch-subtitle">
            Interactive process topology with tag traceability &amp; inspection
          </div>
        </div>

        <div className="ut-sketch-header-right">
          {selectedTag && (
            <button
              type="button"
              className="ut-sketch-clear-btn"
              onClick={handleClearSelection}
              title="Clear selection"
            >
              Clear Selection ✕
            </button>
          )}

          <div className="ut-sketch-live">
            <span />
            INTERACTIVE
          </div>
        </div>
      </div>

      {/* TOOLBAR */}
      <div className="ut-sketch-toolbar">
        <div className="ut-sketch-tool-group">
          <button
            type="button"
            onClick={zoomOut}
            disabled={zoom <= 0.5}
            title="Zoom Out"
          >
            − Out
          </button>
          <span title="Current zoom level">{Math.round(zoom * 100)}%</span>
          <button
            type="button"
            onClick={zoomIn}
            disabled={zoom >= 2.5}
            title="Zoom In"
          >
            + In
          </button>
          <button
            type="button"
            className="ut-sketch-reset"
            onClick={resetZoom}
            title="Reset sketch zoom to 100%"
          >
            Reset Zoom
          </button>
        </div>

        <div className="ut-sketch-legend">
          <span>
            <i className="ut-legend-flow" />
            Process Flow
          </span>
          <span>
            <i className="ut-legend-node" />
            Equipment
          </span>
          <span>
            <i className="ut-legend-signal" />
            Signal Line
          </span>
          <span>
            <i className="ut-legend-instrument" />
            Instrument
          </span>
        </div>
      </div>

      {/* CANVAS */}
      <div className="ut-sketch-canvas">
        {loading && (
          <div className="ut-sketch-loading">
            <div className="ut-sketch-spinner" />
            <strong>Rendering simplified topology</strong>
            <span>Preparing interactive process visualization...</span>
          </div>
        )}

        {error && (
          <div className="ut-sketch-error">
            <strong>Sketch unavailable</strong>
            <span>{error}</span>
          </div>
        )}

        {!error && (
          <div
            className="ut-sketch-svg-stage"
            style={{
              transform: `scale(${zoom})`,
              transformOrigin: "top left",
            }}
          >
            <div ref={containerRef} className="ut-sketch-svg" />
          </div>
        )}
      </div>

      {/* DETAILS PANEL */}
      <div className="ut-sketch-details-panel">
        {selectedDetails ? (
          <div className="ut-details-active ut-fade-in">
            <div className="ut-details-header">
              <div className="ut-details-title-row">
                <span className="ut-details-badge ut-details-tag-badge">
                  {selectedDetails.tag}
                </span>
                <span className="ut-details-type">{selectedDetails.type}</span>
                <span className={`ut-details-status ${selectedDetails.statusClass}`}>
                  {selectedDetails.status}
                </span>
              </div>

              <button
                type="button"
                className="ut-details-clear-icon"
                onClick={handleClearSelection}
                title="Clear selected element"
              >
                ✕
              </button>
            </div>

            <div className="ut-details-grid">
              {/* IO INFO */}
              <div className="ut-details-item">
                <span className="ut-details-label">IO INFORMATION</span>
                <div className="ut-details-value">
                  {selectedDetails.ioType ? (
                    <>
                      <strong>{selectedDetails.ioType}</strong>
                      {selectedDetails.loop && <span> • Loop: {selectedDetails.loop}</span>}
                      {selectedDetails.description && (
                        <div className="ut-details-desc">{selectedDetails.description}</div>
                      )}
                    </>
                  ) : (
                    <span className="ut-details-muted">Non-IO Process Equipment</span>
                  )}
                </div>
              </div>

              {/* CONNECTIONS */}
              <div className="ut-details-item">
                <span className="ut-details-label">CONNECTIONS</span>
                <div className="ut-details-value">
                  {selectedDetails.incoming.length === 0 && selectedDetails.outgoing.length === 0 ? (
                    <span className="ut-details-muted">No direct graph connections</span>
                  ) : (
                    <div className="ut-details-connections">
                      {selectedDetails.incoming.map((inc, i) => (
                        <div key={`inc-${i}`} className="ut-connection-chip ut-conn-in">
                          <span>← from {inc.from}</span>
                          {inc.relation && <small>({inc.relation})</small>}
                        </div>
                      ))}
                      {selectedDetails.outgoing.map((out, i) => (
                        <div key={`out-${i}`} className="ut-connection-chip ut-conn-out">
                          <span>→ to {out.to}</span>
                          {out.relation && <small>({out.relation})</small>}
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              </div>

              {/* COORDINATES */}
              <div className="ut-details-item">
                <span className="ut-details-label">COORDINATES</span>
                <div className="ut-details-value">
                  {selectedDetails.layout ? (
                    <span>
                      Sketch: ({selectedDetails.layout.x}, {selectedDetails.layout.y})
                      {selectedDetails.layout.row && ` [${selectedDetails.layout.row}]`}
                    </span>
                  ) : null}
                  {selectedDetails.bbox ? (
                    <div className="ut-details-coords">
                      Source P&amp;ID BBox: [{selectedDetails.bbox.slice(0, 4).join(", ")}]
                      {selectedDetails.page ? ` (Page ${selectedDetails.page})` : ""}
                    </div>
                  ) : !selectedDetails.layout ? (
                    <span className="ut-details-muted">Coordinates not specified</span>
                  ) : null}
                </div>
              </div>

              {/* VALIDATION */}
              <div className="ut-details-item">
                <span className="ut-details-label">VALIDATION STATUS</span>
                <div className="ut-details-value">
                  <strong>{selectedDetails.status}</strong>
                  {selectedDetails.confidence !== null && (
                    <span className="ut-details-confidence">
                      {" "}• Confidence: {Math.round(selectedDetails.confidence * 100)}%
                    </span>
                  )}
                  {selectedDetails.preservationReasons && (
                    <div className="ut-details-desc">
                      Reasons: {selectedDetails.preservationReasons.join(", ")}
                    </div>
                  )}
                </div>
              </div>
            </div>
          </div>
        ) : (
          <div className="ut-details-empty">
            <span className="ut-click-icon">⌁</span>
            <span>
              Click any equipment or instrument symbol/tag in the sketch above or
              select a row in the table below to inspect details.
            </span>
          </div>
        )}
      </div>

      {/* FOOTER */}
      <div className="ut-sketch-footer">
        <div className="ut-sketch-instruction">
          <span className="ut-click-icon">⌁</span>
          <span>
            {selectedTag
              ? `Selected tag: ${selectedTag}`
              : "Click any equipment or instrument tag in the sketch above to view details and highlight table rows."}
          </span>
        </div>

        <div className="ut-mapping-count">
          <strong>{normalizedMapping.length}</strong>
          <span>traceability links</span>
        </div>
      </div>
    </div>
  );
}
