import React, {
  useEffect,
  useMemo,
  useRef,
  useState,
} from "react";

import {
  getAnalysis,
  getAnalysisPage,
  getAnalysisPageImageUrl,
} from "../services/api";

import DetectionOverlay from "./DetectionOverlay";
import "../styles/pid-viewer.css";


function getItemPage(item) {
  if (item?.page !== undefined && item?.page !== null) {
    return Number(item.page);
  }

  if (
    item?.page_number !== undefined &&
    item?.page_number !== null
  ) {
    return Number(item.page_number);
  }

  return null;
}


function belongsToPage(item, pageNumber) {
  const itemPage = getItemPage(item);

  if (itemPage === null || Number.isNaN(itemPage)) {
    return true;
  }

  return itemPage === pageNumber;
}


function getBbox(item) {
  const bbox = item?.bbox;

  if (!Array.isArray(bbox) || bbox.length < 4) {
    return null;
  }

  const values = bbox.slice(0, 4).map(Number);

  if (
    values.some(
      (value) => Number.isNaN(value)
    )
  ) {
    return null;
  }

  return values;
}


function getLinePoints(item) {
  if (!Array.isArray(item?.points)) {
    return [];
  }

  return item.points
    .filter(
      (point) =>
        Array.isArray(point) &&
        point.length >= 2
    )
    .map((point) => [
      Number(point[0]),
      Number(point[1]),
    ])
    .filter(
      (point) =>
        !Number.isNaN(point[0]) &&
        !Number.isNaN(point[1])
    );
}


export default function PidViewer({
  jobId,
  selectedOriginalId,
  onSelectionChange,
}) {
  const [analysis, setAnalysis] = useState(null);
  const [pageInfo, setPageInfo] = useState(null);
  const [imageDims, setImageDims] = useState(null);
  const [pageNumber, setPageNumber] = useState(1);

  const [zoom, setZoom] = useState(1);
  const [loading, setLoading] = useState(true);
  const [pageLoading, setPageLoading] = useState(false);
  const [error, setError] = useState("");

  const [showSymbols, setShowSymbols] = useState(true);
  const [showOCR, setShowOCR] = useState(true);
  const [showProcessLines, setShowProcessLines] = useState(true);
  const [showInstrumentLines, setShowInstrumentLines] = useState(true);
  const [showUnknownLines, setShowUnknownLines] = useState(false);

  const [selectedItem, setSelectedItem] = useState(null);

  const viewportRef = useRef(null);
  const draggingRef = useRef(false);
  const dragStartRef = useRef({
    x: 0,
    y: 0,
    scrollLeft: 0,
    scrollTop: 0,
  });


  useEffect(() => {
    let active = true;

    async function loadAnalysis() {
      try {
        setLoading(true);
        setError("");

        const data = await getAnalysis(jobId);

        if (!active) {
          return;
        }

        setAnalysis(data);
      } catch (err) {
        if (active) {
          setError(
            err instanceof Error
              ? err.message
              : "Unable to load P&ID analysis."
          );
        }
      } finally {
        if (active) {
          setLoading(false);
        }
      }
    }

    loadAnalysis();

    return () => {
      active = false;
    };
  }, [jobId]);


  useEffect(() => {
    let active = true;

    async function loadPage() {
      try {
        setPageLoading(true);
        setError("");

        const data = await getAnalysisPage(
          jobId,
          pageNumber
        );

        if (!active) {
          return;
        }

        setPageInfo(data);
      } catch (err) {
        if (active) {
          setError(
            err instanceof Error
              ? err.message
              : "Unable to load P&ID page."
          );
        }
      } finally {
        if (active) {
          setPageLoading(false);
        }
      }
    }

    loadPage();

    return () => {
      active = false;
    };
  }, [jobId, pageNumber]);


  useEffect(() => {
    if (!selectedOriginalId) {
      setSelectedItem(null);
      return;
    }

    const item =
      analysis?.symbols?.find(
        (symbol) =>
          symbol.id === selectedOriginalId
      );

    if (item) {
      setSelectedItem(item);
      const itemPage = getItemPage(item);
      if (itemPage && itemPage !== pageNumber) {
        setPageNumber(itemPage);
      }
    }
  }, [analysis, selectedOriginalId]);


  const imageUrl = useMemo(() => {
    return getAnalysisPageImageUrl(
      jobId,
      pageNumber
    );
  }, [jobId, pageNumber]);


  const symbols = useMemo(() => {
    if (!Array.isArray(analysis?.symbols)) {
      return [];
    }

    return analysis.symbols.filter((item) =>
      belongsToPage(item, pageNumber)
    );
  }, [analysis, pageNumber]);


  const ocrResults = useMemo(() => {
    if (!Array.isArray(analysis?.ocr)) {
      return [];
    }

    return analysis.ocr.filter((item) =>
      belongsToPage(item, pageNumber)
    );
  }, [analysis, pageNumber]);


  const lines = useMemo(() => {
    if (!Array.isArray(analysis?.lines)) {
      return [];
    }

    return analysis.lines.filter((item) =>
      belongsToPage(item, pageNumber)
    );
  }, [analysis, pageNumber]);

  const processLines = useMemo(
    () => lines.filter((l) => l.line_type === "process"),
    [lines]
  );

  const instrumentLines = useMemo(
    () => lines.filter((l) => l.line_type === "instrument"),
    [lines]
  );

  const unknownLines = useMemo(
    () =>
      lines.filter(
        (l) => l.line_type !== "process" && l.line_type !== "instrument"
      ),
    [lines]
  );

  const associations = useMemo(
    () => (Array.isArray(analysis?.associations) ? analysis.associations : []),
    [analysis]
  );

  const selectedConnectedLineIds = useMemo(() => {
    if (!selectedItem?.id) return new Set();
    const ids = new Set();
    associations.forEach((a) => {
      if (
        (a.relation === "connects_from" || a.relation === "connects_to") &&
        a.target_id === selectedItem.id
      ) {
        ids.add(a.source_id);
      }
    });
    return ids;
  }, [selectedItem, associations]);

  const selectedConnectionSummary = useMemo(() => {
    if (!selectedItem?.id) return [];
    const linesById = new Map(lines.map((l) => [l.id, l]));
    return associations
      .filter(
        (a) =>
          (a.relation === "connects_from" || a.relation === "connects_to") &&
          a.target_id === selectedItem.id
      )
      .map((a) => ({
        lineId: a.source_id,
        relation: a.relation,
        lineType: linesById.get(a.source_id)?.line_type || "unknown",
      }));
  }, [selectedItem, associations, lines]);

  const canvasWidth = pageInfo?.width || imageDims?.width || 1600;
  const canvasHeight = pageInfo?.height || imageDims?.height || 1200;

  const allLines = Array.isArray(analysis?.lines) ? analysis.lines : [];
  const symbolCount = Array.isArray(analysis?.symbols) ? analysis.symbols.length : 0;
  const ocrCount = Array.isArray(analysis?.ocr) ? analysis.ocr.length : 0;
  const processLineCount =
    analysis?.line_counts?.process ??
    allLines.filter((l) => l.line_type === "process").length;
  const instrumentLineCount =
    analysis?.line_counts?.instrument ??
    allLines.filter((l) => l.line_type === "instrument").length;
  const unknownLineCount =
    analysis?.line_counts?.unknown ??
    allLines.filter((l) => l.line_type !== "process" && l.line_type !== "instrument").length;


  function updateZoom(value) {
    setZoom(
      Math.min(
        Math.max(value, 0.35),
        3
      )
    );
  }


  function zoomIn() {
    updateZoom(zoom + 0.2);
  }


  function zoomOut() {
    updateZoom(zoom - 0.2);
  }


  function resetZoom() {
    updateZoom(1);

    requestAnimationFrame(() => {
      if (viewportRef.current) {
        viewportRef.current.scrollTo({
          left: 0,
          top: 0,
          behavior: "smooth",
        });
      }
    });
  }


  function fitToScreen() {
    if (!viewportRef.current) {
      return;
    }

    const viewportWidth = viewportRef.current.clientWidth - 60;
    const viewportHeight = viewportRef.current.clientHeight - 60;

    const widthScale = viewportWidth / canvasWidth;
    const heightScale = viewportHeight / canvasHeight;

    const fitScale = Math.min(widthScale, heightScale, 1);

    updateZoom(Math.max(0.35, Math.min(fitScale, 1)));

    requestAnimationFrame(() => {
      viewportRef.current?.scrollTo({
        left: 0,
        top: 0,
        behavior: "smooth",
      });
    });
  }


  // Auto-fit once page dimensions load so large 2x P&IDs fit comfortably inside the viewer
  useEffect(() => {
    if (pageInfo && viewportRef.current) {
      fitToScreen();
    }
  }, [pageInfo?.page_number, pageInfo?.width, pageInfo?.height]);


  function previousPage() {
    setPageNumber((value) =>
      Math.max(value - 1, 1)
    );

    setSelectedItem(null);

    if (onSelectionChange) {
      onSelectionChange(null);
    }
  }


  function nextPage() {
    if (!pageInfo) {
      return;
    }

    setPageNumber((value) =>
      Math.min(
        value + 1,
        pageInfo.page_count
      )
    );

    setSelectedItem(null);

    if (onSelectionChange) {
      onSelectionChange(null);
    }
  }


  function handleSymbolSelect(symbol) {
    setSelectedItem(symbol);

    if (onSelectionChange) {
      onSelectionChange(symbol.id);
    }
  }


  function handleCanvasWheel(event) {
    if (!event.ctrlKey) {
      return;
    }

    event.preventDefault();

    const amount =
      event.deltaY < 0
        ? 0.1
        : -0.1;

    updateZoom(zoom + amount);
  }


  function handleMouseDown(event) {
    if (
      event.button !== 0 ||
      !viewportRef.current
    ) {
      return;
    }

    draggingRef.current = true;

    dragStartRef.current = {
      x: event.clientX,
      y: event.clientY,
      scrollLeft:
        viewportRef.current.scrollLeft,
      scrollTop:
        viewportRef.current.scrollTop,
    };

    viewportRef.current.classList.add(
      "is-dragging"
    );
  }


  function handleMouseMove(event) {
    if (
      !draggingRef.current ||
      !viewportRef.current
    ) {
      return;
    }

    const deltaX =
      event.clientX -
      dragStartRef.current.x;

    const deltaY =
      event.clientY -
      dragStartRef.current.y;

    viewportRef.current.scrollLeft =
      dragStartRef.current.scrollLeft -
      deltaX;

    viewportRef.current.scrollTop =
      dragStartRef.current.scrollTop -
      deltaY;
  }


  function stopDragging() {
    draggingRef.current = false;

    viewportRef.current?.classList.remove(
      "is-dragging"
    );
  }


  if (loading) {
    return (
      <div className="ut-pid-viewer-state">
        <div className="ut-analysis-loader" />

        <div>
          <strong>
            Loading P&amp;ID analysis
          </strong>

          <span>
            Preparing detected engineering objects...
          </span>
        </div>
      </div>
    );
  }


  if (error) {
    return (
      <div className="ut-pid-viewer-error">
        <div className="ut-error-icon">
          !
        </div>

        <div>
          <strong>
            Unable to load analysis
          </strong>

          <span>{error}</span>
        </div>
      </div>
    );
  }

  const visibleLines = [
    ...(showProcessLines ? processLines : []),
    ...(showInstrumentLines ? instrumentLines : []),
    ...(showUnknownLines ? unknownLines : []),
  ];


  return (
    <div className="ut-pid-viewer">

      <div className="ut-pid-toolbar">

        <div className="ut-pid-toolbar-title">
          <div className="ut-pid-document-icon">
            P&amp;ID
          </div>

          <div>
            <strong>
              Customer Process Drawing
            </strong>

            <span>
              Visual analysis and detection overlay
            </span>
          </div>
        </div>

        <div className="ut-pid-toolbar-controls">

          <button
            type="button"
            className="ut-tool-button"
            onClick={fitToScreen}
            title="Fit drawing to viewer"
          >
            <span>Fit View</span>
          </button>

          <button
            type="button"
            className="ut-tool-button"
            onClick={zoomOut}
            disabled={zoom <= 0.35}
            title="Zoom Out"
          >
            − Out
          </button>

          <div className="ut-zoom-value" title="Current zoom level">
            {Math.round(zoom * 100)}%
          </div>

          <button
            type="button"
            className="ut-tool-button"
            onClick={zoomIn}
            disabled={zoom >= 3}
            title="Zoom In"
          >
            + In
          </button>

          <button
            type="button"
            className="ut-tool-button"
            onClick={resetZoom}
            title="Reset zoom to 100%"
          >
            Reset Zoom
          </button>

        </div>

      </div>


      <div className="ut-pid-content">

        <aside className="ut-pid-sidebar">

          <div className="ut-sidebar-section">
            <div className="ut-sidebar-label">
              DOCUMENT
            </div>

            <div className="ut-page-control">

              <button
                type="button"
                onClick={previousPage}
                disabled={
                  pageNumber <= 1 ||
                  pageLoading
                }
              >
                ←
              </button>

              <div>
                <strong>
                  {pageNumber}
                </strong>

                <span>
                  / {pageInfo?.page_count || 1}
                </span>
              </div>

              <button
                type="button"
                onClick={nextPage}
                disabled={
                  !pageInfo ||
                  pageNumber >=
                    pageInfo.page_count ||
                  pageLoading
                }
              >
                →
              </button>

            </div>
          </div>


          <div className="ut-sidebar-section">
            <div className="ut-sidebar-label">
              DETECTION LAYERS
            </div>

            <button
              type="button"
              className={`ut-layer-toggle ${
                showSymbols
                  ? "is-enabled"
                  : ""
              }`}
              onClick={() =>
                setShowSymbols(
                  (value) => !value
                )
              }
            >
              <span className="ut-layer-marker symbol" />

              <span>
                <strong>
                  Equipment / Symbols
                </strong>

                <small>
                  {symbols.length} on page
                </small>
              </span>

              <i>
                {showSymbols ? "ON" : "OFF"}
              </i>
            </button>


            <button
              type="button"
              className={`ut-layer-toggle ${
                showOCR
                  ? "is-enabled"
                  : ""
              }`}
              onClick={() =>
                setShowOCR(
                  (value) => !value
                )
              }
            >
              <span className="ut-layer-marker ocr" />

              <span>
                <strong>
                  OCR / Tags
                </strong>

                <small>
                  {ocrResults.length} on page
                </small>
              </span>

              <i>
                {showOCR ? "ON" : "OFF"}
              </i>
            </button>


            <button
              type="button"
              className={`ut-layer-toggle ${
                showProcessLines
                  ? "is-enabled"
                  : ""
              }`}
              onClick={() =>
                setShowProcessLines(
                  (value) => !value
                )
              }
            >
              <span className="ut-layer-marker line" />

              <span>
                <strong>
                  Process Lines
                </strong>

                <small>
                  {processLines.length} on page
                </small>
              </span>

              <i>
                {showProcessLines ? "ON" : "OFF"}
              </i>
            </button>


            <button
              type="button"
              className={`ut-layer-toggle ${
                showInstrumentLines
                  ? "is-enabled"
                  : ""
              }`}
              onClick={() =>
                setShowInstrumentLines(
                  (value) => !value
                )
              }
            >
              <span className="ut-layer-marker inst-line" />

              <span>
                <strong>
                  Instrument Lines
                </strong>

                <small>
                  {instrumentLines.length} on page
                </small>
              </span>

              <i>
                {showInstrumentLines ? "ON" : "OFF"}
              </i>
            </button>


            <button
              type="button"
              className={`ut-layer-toggle ${
                showUnknownLines
                  ? "is-enabled"
                  : ""
              }`}
              onClick={() =>
                setShowUnknownLines(
                  (value) => !value
                )
              }
            >
              <span className="ut-layer-marker unknown-line" />

              <span>
                <strong>
                  Unclassified Lines
                </strong>

                <small>
                  {unknownLines.length} on page
                </small>
              </span>

              <i>
                {showUnknownLines ? "ON" : "OFF"}
              </i>
            </button>
          </div>


          <div className="ut-sidebar-section">
            <div className="ut-sidebar-label">
              DETECTION SUMMARY
            </div>

            <div className="ut-detection-stat">
              <span>Symbols</span>
              <strong>{symbolCount}</strong>
            </div>

            <div className="ut-detection-stat">
              <span>OCR Results</span>
              <strong>{ocrCount}</strong>
            </div>

            <div className="ut-detection-stat">
              <span>Process Lines</span>
              <strong>{processLineCount}</strong>
            </div>

            <div className="ut-detection-stat">
              <span>Instrument Lines</span>
              <strong>{instrumentLineCount}</strong>
            </div>

            <div className="ut-detection-stat">
              <span>Unclassified Lines</span>
              <strong>{unknownLineCount}</strong>
            </div>
          </div>


          <div className="ut-sidebar-hint">
            <span>TIP</span>

            <p>
              Drag the drawing to pan.
              Hold Ctrl and use the mouse
              wheel to zoom. Click any symbol to inspect connected lines.
            </p>
          </div>

        </aside>


        <section className="ut-pid-canvas-section">

          <div
            ref={viewportRef}
            className="ut-pid-canvas"
            onWheel={handleCanvasWheel}
            onMouseDown={handleMouseDown}
            onMouseMove={handleMouseMove}
            onMouseUp={stopDragging}
            onMouseLeave={stopDragging}
          >

            <div className="ut-pid-canvas-badge">
              <span />
              PAGE {pageNumber}
            </div>

            {pageLoading && (
              <div className="ut-page-loading">
                <div className="ut-mini-spinner" />
                Loading page...
              </div>
            )}

            <div
              className="ut-pid-document"
              style={{
                width: canvasWidth,
                height: canvasHeight,
                transform: `scale(${zoom})`,
              }}
            >

              <img
                src={imageUrl}
                alt={`P&ID page ${pageNumber}`}
                draggable="false"
                decoding="async"
                onLoad={(e) => {
                  const nw = e.currentTarget.naturalWidth;
                  const nh = e.currentTarget.naturalHeight;
                  if (nw && nh) {
                    setImageDims({ width: nw, height: nh });
                  }
                }}
              />

              <svg
                className="ut-pid-lines-layer"
                viewBox={`0 0 ${canvasWidth} ${canvasHeight}`}
                preserveAspectRatio="none"
              >
                {visibleLines.map((line, index) => {
                  const points = getLinePoints(line);
                  if (points.length < 2) {
                    return null;
                  }

                  const pointString = points
                    .map(([x, y]) => `${x},${y}`)
                    .join(" ");

                  const lineType = line.line_type || "unknown";
                  const isHighlighted = selectedConnectedLineIds.has(line.id);

                  let lineClass = "ut-unknown-line";
                  if (lineType === "process") {
                    lineClass = "ut-process-line-path";
                  } else if (lineType === "instrument") {
                    lineClass = "ut-instrument-line-path";
                  }

                  const firstPt = points[0];
                  const lastPt = points[points.length - 1];

                  return (
                    <g
                      key={line.id || `line-${index}`}
                      className={`${lineClass} ${isHighlighted ? "is-highlighted" : ""}`}
                    >
                      <polyline
                        points={pointString}
                        fill="none"
                        strokeWidth={isHighlighted ? "5" : lineType === "process" ? "3.5" : "2.5"}
                        vectorEffect="non-scaling-stroke"
                      />
                      {(lineType === "process" || lineType === "instrument" || isHighlighted) && (
                        <>
                          <circle cx={firstPt[0]} cy={firstPt[1]} r={isHighlighted ? 5 : 4} />
                          <circle cx={lastPt[0]} cy={lastPt[1]} r={isHighlighted ? 5 : 4} />
                        </>
                      )}
                    </g>
                  );
                })}
              </svg>


              {showSymbols &&
                symbols.map((symbol, index) => {
                  const bbox = getBbox(symbol);
                  if (!bbox) {
                    return null;
                  }

                  const [x1, y1, x2, y2] = bbox;
                  const isSelected = selectedItem?.id === symbol.id;

                  return (
                    <DetectionOverlay
                      key={symbol.id || `symbol-${index}`}
                      type="symbol"
                      item={symbol}
                      x={x1}
                      y={y1}
                      width={x2 - x1}
                      height={y2 - y1}
                      selected={isSelected}
                      onClick={() => handleSymbolSelect(symbol)}
                    />
                  );
                })}


              {showOCR &&
                ocrResults.map((item, index) => {
                  const bbox = getBbox(item);
                  if (!bbox) {
                    return null;
                  }

                  const [x1, y1, x2, y2] = bbox;

                  return (
                    <DetectionOverlay
                      key={item.id || `ocr-${index}`}
                      type="ocr"
                      item={item}
                      x={x1}
                      y={y1}
                      width={x2 - x1}
                      height={y2 - y1}
                    />
                  );
                })}

            </div>

          </div>

          {selectedItem && (
            <div className="ut-selection-panel">

              <div className="ut-selection-heading">
                <div>
                  <span>
                    SELECTED DETECTION
                  </span>

                  <strong>
                    {selectedItem.tag ||
                      selectedItem.class_name ||
                      selectedItem.id}
                  </strong>
                </div>

                <button
                  type="button"
                  title="Clear selection"
                  onClick={() => {
                    setSelectedItem(null);

                    if (onSelectionChange) {
                      onSelectionChange(null);
                    }
                  }}
                >
                  Clear ×
                </button>
              </div>

              <div className="ut-selection-details">

                <div>
                  <span>TYPE</span>
                  <strong>
                    {selectedItem.class_name ||
                      "Unknown"}
                  </strong>
                </div>

                <div>
                  <span>ID</span>
                  <strong>
                    {selectedItem.id ||
                      "—"}
                  </strong>
                </div>

                <div>
                  <span>PAGE</span>
                  <strong>
                    {getItemPage(
                      selectedItem
                    ) ?? pageNumber}
                  </strong>
                </div>

                <div>
                  <span>CONFIDENCE</span>
                  <strong>
                    {selectedItem.confidence !==
                    undefined &&
                    selectedItem.confidence !==
                    null
                      ? `${(
                          Number(
                            selectedItem.confidence
                          ) * 100
                        ).toFixed(1)}%`
                      : "N/A"}
                  </strong>
                </div>

              </div>

              {selectedConnectionSummary.length > 0 && (
                <div className="ut-selection-connections">
                  <span>LINKED LINES ({selectedConnectionSummary.length})</span>
                  <div className="ut-selection-conn-list">
                    {selectedConnectionSummary.map((conn, idx) => (
                      <span
                        key={`${conn.lineId}-${idx}`}
                        className={`ut-selection-conn-chip is-${conn.lineType}`}
                      >
                        {conn.lineId} ({conn.lineType} · {conn.relation})
                      </span>
                    ))}
                  </div>
                </div>
              )}

            </div>
          )}

        </section>

      </div>

    </div>
  );
}
