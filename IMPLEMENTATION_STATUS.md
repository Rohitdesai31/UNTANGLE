# UNTANGLE — Implementation Status

**Last Updated:** 2026-12-12

| Area | Component | Status | Notes |
|---|---|---|---|
| **M1 Vision** | PDF rendering (`pdf_processor.py`) | Completed & Verified | Renders 2× PNGs (`pages.json`); rejects empty, corrupted, or password-locked PDFs. |
| **M1 Vision** | YOLO symbol detection (`detector.py`) | Completed & Verified | Caches `YOLO` model singleton; sandbox-safe `YOLO_CONFIG_DIR` fallback; tank/vessel duplicate suppression. |
| **M1 Vision** | EasyOCR (`ocr.py`) | Completed & Verified | Extracts page text entries with bounding boxes and confidence. |
| **M1 Vision** | IO Excel parser (`io_parser.py`) | Completed & Verified | Supports `.xlsx`/`.xls`, flexible header aliases, tag normalization, default `expected_status`. |
| **M1 Vision** | Line & connection detection (`line_detector.py`) | Completed & Verified | Fixed inverted outside-bbox endpoint signs; filters symbol/OCR interior noise; emits `taps_line` and `connects_line`. |
| **M2 Topology** | Graph builder (`graph_builder.py`) | Completed & Verified | Builds `process` edges (direct & multi-segment chains) + `instrument` signal edges (`instrument_signal`, `instrument_tap`); preserves `type` + `class_name`; tracks extra/duplicate IO tags. |
| **M2 Topology** | Validation (`topology_validator.py`) | Completed & Verified | Detects disconnected equipment, unresolved lines, flow conflicts, branches/merges, duplicate/missing tags. |
| **M2 Topology** | Multipage (`multipage.py`) | Implemented (Unit-tested) | Helper functions tested; single-page and page-filtered M1/M2 flow integrated in pipeline. |
| **M3 Simplify** | Preservation & simplify (`preservation.py`, `simplify.py`) | Completed & Verified | Fixed `type`/`class_name` and `pump_patterns` key mismatches; preserves unresolved line metadata. |
| **M3 Simplify** | Layout & routing (`layout.py`, `routing.py`) | Completed & Verified | Left-to-right equipment, dynamic gap for multi-instrument groups, orthogonal conflict-aware routing. |
| **M3 Simplify** | SVG sketch (`svg_generator.py`) | Completed & Verified | Orthogonal port clipping (no diagonals), reverse-flow arrow support, staggered orthogonal signal lines, XML escaping. |
| **M3 Simplify** | Audit (`audit.py`) | Completed & Verified | Computes IO coverage, missing/extra/duplicate tags, per-tag explanations, and `shared/schemas.py` `Audit` fields. |
| **M4 Platform** | Persistent job store & validation (`job_service.py`, `validation_service.py`) | Completed & Verified | Disk persistence under `data/jobs/`, safe `job_id` validation, false-completion guard (`e02353af` -> `failed`). |
| **M4 Platform** | API routes (`jobs.py`, `upload.py`, `results.py`, `analysis.py`, `corrections.py`) | Completed & Verified | Sync + async processing endpoints, 2× pixel dims in `/analysis/page/{n}`, 409 guard on missing M1 detections, configurable CORS. |
| **Frontend UI** | Customer P&ID Viewer (`PidViewer.jsx`) | Completed & Verified | Pixel-aligned 2× overlays, separate Process/Instrument/Unclassified line layers, endpoint dots, symbol-to-line highlight, accurate counts. |
| **Frontend UI** | Simplified Sketch & Results (`SketchViewer.jsx`, `Results.jsx`, `TagTable.jsx`, `AuditReport.jsx`) | Completed & Verified | Real audit status/coverage, bidirectional selection across P&ID/Sketch/Table, SVG/CSV/JSON downloads, async stage polling. |
| **Frontend UI** | Corrections UI | Not Implemented | Backend `/corrections` endpoints exist and are tested; no dedicated frontend edit modal yet. |
| **Docker** | `Dockerfile`, `docker-compose.yml`, `.dockerignore` | Updated (Not rebuilt in this session) | Added `PYTHONUNBUFFERED=1`, `YOLO_CONFIG_DIR=/tmp/ultralytics`, excluded `data - Copy` and `data/jobs/*`. Docker daemon was not running on host during session. |

