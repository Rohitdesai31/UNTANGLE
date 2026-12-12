# UNTANGLE — Project Audit

**Audit Date:** 2026-12-12  
**Repository:** `d:\Untangle`  
**Scope:** Full-stack audit of M1 (`m1_vision/`), M2 (`m2_topology/`), M3 (`m3_simplify/`), M4 (`api/`, `shared/`), Frontend (`ui/`), Docker (`Dockerfile`, `docker-compose.yml`), storage (`data/`), and tests (`tests/`).

---

## 1. Existing Architecture

UNTANGLE follows a four-module pipeline architecture connected via JSON file contracts under `data/uploads/<job_id>`, `data/intermediate/<job_id>`, and `data/outputs/<job_id>`:

- **Frontend (`ui/`)**: React 19 + Vite 7 + Bootstrap 5 SPA (`Home.jsx`, `Processing.jsx`, `PidAnalysis.jsx`, `Results.jsx`) with components `UploadPanel`, `PidViewer`, `DetectionOverlay`, `SketchViewer`, `TagTable`, `AuditReport`, and `Header`. Communicates with FastAPI at `http://127.0.0.1:8000/api` (`ui/src/services/api.js`) and persists workflow state in `localStorage` + URL query params (`ui/src/services/storage.js`).
- **Backend API & Integration (`api/`, `shared/`)**: FastAPI app (`api/main.py`) with routers `jobs`, `upload`, `results`, `analysis`, `corrections`, and services `job_service`, `upload_service`, `m1_service`, `m1_output_service`, `m1_contract_service`, `pipeline_service`, and `validation_service` (empty). Canonical Pydantic schemas live in `shared/schemas.py` and `shared/enums.py`.
- **M1 Vision (`m1_vision/`)**: Converts P&ID PDFs/images to PNG (`pdf_processor.py`, `preprocess.py`), detects 8 symbol classes via YOLOv8 `models/best.pt` (`detector.py`), extracts text via EasyOCR (`ocr.py`), parses Excel IO lists (`io_parser.py`), normalizes and associates tags (`tag_normalizer.py`, `association.py`), and detects/filters/merges/associates/classifies orthogonal lines (`line_detector.py`).
- **M2 Topology (`m2_topology/`)**: Builds a directed NetworkX graph from M1 outputs (`graph_builder.py`), infers flow direction (`flow_direction.py`), detects T/X junctions (`junction_detection.py`), detects duty/standby pump patterns (`pump_patterns.py`), provides multipage helpers (`multipage.py`), and validates topology (`topology_validator.py`).
- **M3 Simplification (`m3_simplify/`)**: Marks preserved nodes/edges (`preservation.py`), builds `graph_simple.json` (`simplify.py`), lays out equipment left-to-right and instruments below (`layout.py`), routes orthogonal edges avoiding crossings (`routing.py`), renders interactive SVG + element mapping (`svg_generator.py`), and generates the engineering audit (`audit.py`).
- **Deployment (`Dockerfile`, `docker-compose.yml`)**: Python 3.12-slim container running `uvicorn api.main:app` on port `8000` with `./data:/app/data` volume mount.

---

## 2. Completed Functionality

- **Job Upload & Routing Skeleton**: Job creation (`POST /api/jobs`), PDF/Excel extension & size validation (`upload_service.py`), PDF rendering via PyMuPDF (`pdf_processor.py`), and download endpoints (`/sketch`, `/pid`, `/audit`, `/graph`, `/graph-simple`, `/mapping`) are implemented.
- **Core M1 Primitives**: YOLO inference (`detector.py`), EasyOCR page reading (`ocr.py`), tag normalization (`tag_normalizer.py`), split-tag reconstruction and IO matching (`association.py`), and Hough-based orthogonal line detection + segment merging (`line_detector.py`) are implemented.
- **Core M2 Primitives**: Directed graph construction, flow direction inference, T/X junction classification, duty/standby pump detection, and topology validation (`topology_validator.py`) are implemented and covered by unit tests (48 non-API unit tests pass).
- **Core M3 Primitives**: Simplification filtering, orthogonal conflict-aware routing (`routing.py`), SVG XML escaping and interactive `<g data-tag="...">` generation (`svg_generator.py`), and audit reporting (`audit.py`) are implemented.
- **Frontend Workflow & Interactive UI**: Four-step workflow (`upload` → `processing` → `pid` → `results`) with URL/localStorage recovery, interactive SVG click-to-highlight synced with `TagTable`, and CSV/SVG exports.

---

## 3. Incomplete Functionality

1. **Empty Modules**: `api/services/validation_service.py`, `m1_vision/junctions.py`, `m1_vision/crossover.py`, `scripts/run_pipeline.py`, and `scripts/validate_output.py` are 0-byte empty files.
2. **Database / Persistent Job Store**: `api/services/job_service.py` is purely in-memory (`self._jobs: dict[str, Job] = {}`). Server restarts lose all job records even when `data/` artifacts exist on disk.
3. **Corrections Loop**: `api/routes/corrections.py` saves `corrections.json`, but corrections are not applied to the graph/sketch/audit or exposed in the UI.
4. **IO List Flexibility**: `m1_vision/io_parser.py` strictly requires exact column names (`Tag`, `Description`, `Type`, `Process Variable`, `Loop / Number`), fails or drops `expected_status` if `"Expected Status"` is absent, and doesn't report duplicate or extra tags.
5. **Multipage Topology Integration**: `m2_topology/multipage.py` is not wired into `graph_builder.py` / `pipeline_service.py`.
6. **Upload `.xls` Handling**: `upload_service.py` always saves `io_file` as `io_list.xlsx` even when a `.xls` file is uploaded, and `m1_service.py` hardcodes `io_list.xlsx`.

---

## 4. Confirmed Bugs

### Critical Bug 1: False Completion Without Detection Files (`e02353af-49f7-48ba-9fda-581a7dcf3d37`)
- **Symptom**: Job `e02353af-49f7-48ba-9fda-581a7dcf3d37` has `pid.pdf`, `io_list.xlsx`, `m1_input.json` (`status: "prepared"`), and `pages/page_1.png`, yet has NO `symbols.json`, `ocr.json`, `lines.json`, `associations.json`, or `io_list.json`. Despite missing M1 detections, `data/outputs/e02353af-.../` was populated from `fixtures/` (`TK-101` at `[100,220,220,400]`) and marked completed, while `/analysis` returns empty arrays `symbols: []`, `ocr: []`, `lines: []`.
- **Root Causes**:
  1. `api/services/pipeline_service.py` (`lines 89-134`) silently falls back to `FIXTURE_DIR` (`input_source = "fixture"`) whenever `m1_output_service.outputs_available(job_id)` is `False` — even for real uploaded jobs.
  2. `api/routes/analysis.py` (`lines 29-37, 52-69`) uses `load_json_if_exists(...)` which silently returns `[]` for missing `symbols.json`, `ocr.json`, and `lines.json`, hiding failed or incomplete M1 runs.
  3. `api/services/job_service.py` stores jobs only in memory without disk persistence, stage tracking, or error metadata, so restarts lose failed/completed state and `/status` returns 404 for existing jobs on disk.
  4. `api/routes/jobs.py` runs `pipeline_service.process_job(job_id)` synchronously inside the HTTP handler without validating final output artifacts (`graph.json`, `graph_simple.json`, `mapping.json`, `audit.json`, `sketch.svg`) or intermediate M1 files before marking `completed`.

### Critical Bug 2: Customer Process Drawing (`PidViewer.jsx`) Coordinate & Layer Mismatch
- **Symptom**: In Customer Process Drawing (`PidViewer.jsx`), detected symbols, OCR boxes, and process/instrument lines are misaligned or clipped outside the drawing, and all lines render uniformly without distinguishing process/instrument/unknown types.
- **Root Causes**:
  1. `api/routes/analysis.py` (`lines 111-112`) returns `page.rect.width` and `page.rect.height` in **1× PDF points** (e.g., `841.89 × 595.28`), whereas `get_analysis_page_image()` (`line 183`) and `pdf_processor.py` (`line 17`) render `page_1.png` at **`2×` scale** (`1684 × 1191` pixels), which is the coordinate space used by all M1 detections (`symbols.json`, `ocr.json`, `lines.json`). `PidViewer.jsx` sizes the canvas and `<svg viewBox>` to `pageInfo.width × pageInfo.height` (`842 × 595`) while shrinking the `1684 × 1191` PNG with `width: 100%; height: 100%`, causing 2× coordinate offset and clipping.
  2. `PidViewer.jsx` (`lines 35-46`) `belongsToPage()` returns `itemPage === pageNumber || itemPage === pageNumber - 1`, leaking page 1 detections onto page 2 in multipage PDFs.
  3. `PidViewer.jsx` (`lines 271-275, 754-755`) counts all lines (including `unknown` lines) as `"Process Lines"` and renders all lines with the same green `.ut-process-line` style without showing `connects_from`/`connects_to` connections or distinguishing `process`, `instrument`, and `unknown` lines.

### Critical Bug 3: M1 Line-to-Symbol Endpoint Association & Connection Failures
- **Symptom**: Real line connections between equipment and instruments are dropped (`b5126511` has 0 graph edges and 3 unresolved process lines; `TT-101` line `LINE-0027` fails to associate with `R-101`).
- **Root Causes**:
  1. `m1_vision/line_detector.py` `validate_endpoint_connection()` (`lines 573-582` and `631-640`) has **inverted comparison operators** in all four outside-bbox checks (`px < x1` checks `ox > px` instead of `ox < px`; `px > x2` checks `ox < px` instead of `ox > px`; `py < y1` checks `oy > py` instead of `oy < py`; `py > y2` checks `oy < py` instead of `oy > py`). Every line whose endpoint stops 1–15 px outside a symbol's bounding box is falsely rejected!
  2. `m1_vision/line_detector.py` `detect_lines()` / `merge_line_segments()` only builds straight 2-point horizontal/vertical segments (`points[0]` to `points[1]`) and does not trace or link L-bends/T-junctions (e.g., instrument tap lines `FT-101` / `FIC-101` meeting a horizontal process pipe, or two orthogonal pipe segments meeting at an elbow) or handle lines passing along/near symbol boundaries when arrow tips break a line segment.
  3. `m1_vision/io_parser.py` (`lines 50-53`) omits `expected_status` when `"Expected Status"` is not a column in Excel, which violates `m1_contract_service.py` (`line 180`) requiring `expected_status`.

### Critical Bug 4: M2 Topology Connection Extraction Drops Instrument & T-Junction Connections
- **Root Causes**:
  1. `m2_topology/graph_builder.py` (`lines 121-237`) only builds edges for `line_type == "process"` with direct `connects_from` + `connects_to` symbol endpoints. Direct instrument-to-equipment connections (e.g., `R-101` → `TT-101` via `LINE-0027`, or `R-101` → `LT-101`), T-junctions where an instrument taps into a process pipe between two equipment nodes (e.g., `FT-101` tapping `P-101` → `FCV-101`), and L-shaped orthogonal pipe chains via `shared_endpoint` junctions are ignored.
  2. `m2_topology/graph_builder.py` (`line 91`) stores `"type"` on nodes instead of `"class_name"`.

### Critical Bug 5: M3 Simplification, Layout, Routing & Sketch SVG Connection Bugs
- **Root Causes**:
  1. `m3_simplify/preservation.py` (`line 82`) reads `node.get("class_name", "")` which is always `""` on M2 nodes (M2 sets `"type"`), and (`line 69`) reads `pattern.get("pattern")` instead of `"type"` from `pump_patterns.py`. Also `pipeline_service.py` (`line 201`) calls `mark_preserved_nodes(graph)` instead of `apply_preservation_rules(graph)`.
  2. `m3_simplify/svg_generator.py` (`lines 252, 237-243`) shifts `start_pt`/`end_pt` X coordinates (`x1 ± s_offset_x`) while keeping interior `raw_route[1:-1]` points unchanged, turning orthogonal detours into **diagonal/broken lines**. It also draws arrows at `target` even when `flow_direction == "reverse"`.
  3. `m3_simplify/svg_generator.py` (`lines 305-317`) draws instrument signal lines as straight vertical lines from `(ix, iy - 26)` to `(ix, rel_y + 36)`. When multiple instruments are horizontally offset around an equipment node (`offset_step = 95`), the vertical line misses the equipment symbol entirely. Furthermore, explicit instrument edges in `graph_simple.edges` were not rendered cleanly as orthogonal signal connections to their target equipment/pipe.
  4. `m3_simplify/audit.py` outputs keys (`overall`, `io_coverage_percent`, `found_io_tags`, `missing_io_tags`) that differ from `shared/schemas.py` (`status`, `io_coverage`, `found_tags`, `missing_tags`, `connections_valid`, `flow_valid`, `validation_checks`).

### Critical Bug 6: Frontend Integration & UI Bugs
- **Root Causes**:
  1. `Results.jsx` (`line 174`) reads `audit.status || "PASS"` (defaulting to `"PASS"` when `audit.py` only set `overall`), and hardcodes `"VALIDATED"` (`line 156`) and `"UNTANGLE analysis completed successfully."` (`line 559`) regardless of audit/topology failure.
  2. `Results.jsx` (`line 224`) initializes `mapping` fallback as `[]` while `create_mapping` returns `{nodes: {}, edges: {}}`.
  3. `TagTable.jsx` (`lines 70-74`) classifies `"valve"` as `"Instrument"` and omits `"instrument"` class name when checking `isInst`.
  4. `UploadPanel.jsx` (`lines 117-121`) switches to `Processing` and calls `await processJob(job.id)` synchronously while `Processing.jsx` polls `/status`. If `processJob` rejects or times out, `UploadPanel` has already unmounted so the error in `UploadPanel` is lost.
  5. `PidViewer.jsx` (`line 204`) only highlights when `selectedOriginalId` changes, not synced bidirectionally with `SketchViewer` tag selection when `selectedOriginalId` is cleared or clicked on `PidViewer`.

---

## 5. Integration Problems

1. **M1 → M4**: `io_parser.py` vs `m1_contract_service.py` mismatch on `expected_status`; `pipeline_service.py` fixture fallback masks M1 failures.
2. **M2 → M3**: `graph_builder.py` uses `type` while `preservation.py` checked `class_name`; `pump_patterns.py` uses `type` while `preservation.py` checked `pattern`; `pipeline_service.py` skipped `apply_preservation_rules`.
3. **M3 → Shared/UI**: `audit.py` vs `shared/schemas.py` `Audit` vs `Results.jsx` / `AuditReport.jsx` field naming mismatch.
4. **M4 Analysis → UI**: `analysis.py` returns PDF-point dimensions while M1 and `page_1.png` use 2× rendered pixel coordinates.
5. **Runtime Environment**: `ultralytics` writes settings to `%APPDATA%\Ultralytics\settings.json` (fails under restricted sandboxes unless `YOLO_CONFIG_DIR` is configurable), and `detector.py` reloads `YOLO(model_path)` on every page/job instead of caching.

---

## 6. Security and Performance Problems

- **Security**:
  - No path-traversal / UUID validation on `job_id` in routes (`jobs.py`, `upload.py`, `results.py`, `analysis.py`, `corrections.py`).
  - `CORS` origins hardcoded in `api/main.py` instead of configurable env vars.
  - Raw exception strings written or exposed without structured sanitization in some places.
  - Uploaded PDFs/Excel files not validated for actual magic bytes / corrupted / password-protected / empty content at upload time.
- **Performance**:
  - `detector.py` instantiates `YOLO(str(model_path))` on **every page** of every job instead of caching the loaded model singleton.
  - `POST /api/jobs/{job_id}/process` blocks the FastAPI worker synchronously during M1 YOLO+EasyOCR inference unless run in background / worker thread.
  - `analysis.py` re-opens the PDF on every `/analysis/page/{n}/image` request even when `page_{n}.png` already exists on disk (and duplicates image rendering between `m1_vision/pdf_processor.py` and `analysis.py`).

---

## 7. Testing Gaps

- `tests/test_api.py`, `test_error_handling.py`, `test_m1_integration.py`, `test_new_features.py`, `test_pipeline.py` fail collection inside restricted environments due to Ultralytics `settings.json` permission error when `YOLO_CONFIG_DIR` is not set.
- Missing tests for:
  - False-completion bug (`e02353af`-style missing M1 intermediate files must NOT mark job `completed` or fall back to fixtures for uploaded jobs).
  - Corrupted/empty/password-protected PDFs and invalid/empty Excel IO lists.
  - Outside-bbox endpoint connection validation in `m1_vision/line_detector.py`.
  - Instrument & T-junction edge construction in `m2_topology/graph_builder.py`.
  - Orthogonal routing & port clipping in `m3_simplify/svg_generator.py`.
  - Audit field compatibility (`io_coverage`, `status`, `found_tags`, `missing_tags`, `validation_checks`, duplicate/extra/uncertain tags).
  - `analysis.py` page pixel dimensions matching `page_1.png` / `pages.json`.
  - Job persistence across `JobService` restarts.
  - Frontend Vite production build (`npm run build`) and acceptance tests (`test_features_acceptance.js`).

---

## 8. Prioritized Implementation Plan

1. **Phase 2 — Critical Processing & Job-Status Fixes**: Persist jobs to disk (`data/jobs/<job_id>.json` / `JobService`), remove silent fixture fallback for real/incomplete jobs, validate mandatory M1 and M3 outputs before marking `completed`, return explicit stage errors (`error.json` + job status `failed`), and support non-blocking background execution cleanly while preserving synchronous API compatibility.
2. **Phase 3 — M1 Vision, Line & OCR Integration**: Fix `validate_endpoint_connection()` outside-bbox sign bugs, improve orthogonal line linking/corner/T-junction association and arrow/instrument detection, cache YOLO model, ensure `io_parser.py` handles `.xls`/`.xlsx` flexible column headers and `expected_status`, and validate PDF/Excel inputs robustly.
3. **Phase 4 — M2 Topology & Connections**: Fix `graph_builder.py` to build true equipment-to-equipment AND instrument-to-equipment/process-line edges (including T-junction taps and shared-endpoint orthogonal pipe chains) strictly from M1 evidence without inventing fake connections; preserve `class_name` + `type`.
4. **Phase 5 — M3 Simplification, Routing & SVG Sketch**: Fix `preservation.py` (`type`/`class_name` and `pump_patterns`), fix `svg_generator.py` orthogonal port-clipped routing, reverse-flow arrow orientation, and clean orthogonal instrument signal lines; generate crisp, non-overlapping process & instrument connections.
5. **Phase 6 — IO List Matching & Audit**: Support flexible Excel layouts, duplicate/extra/uncertain tag detection, accurate coverage calculation, and align `audit.py` output with both `shared/schemas.py` and UI fields.
6. **Phase 7 — Backend APIs, Data Contracts & Storage**: Fix `analysis.py` pixel dimensions (`image_width`/`image_height` matching `pages.json` / rendered PNG), validate `job_id` against path traversal, avoid returning empty `[]` on missing/failed M1 outputs, and wire `validation_service.py`.
7. **Phase 8 — Frontend UI & Viewer Fixes**: Fix `PidViewer.jsx` coordinate scaling (`pageInfo` pixel dimensions + natural image fallback), fix multipage filtering (`itemPage === pageNumber`), distinguish process vs instrument vs unknown lines and accurate counts in `PidViewer`, fix `Results.jsx` / `TagTable.jsx` / `UploadPanel.jsx` / `SketchViewer.jsx` status & connection display.
8. **Phase 9 — Docker, Security & Performance**: Model singleton caching, safe `YOLO_CONFIG_DIR` fallback, path validation, `Dockerfile`/`docker-compose.yml` verification.
9. **Phase 10 — Full Regression & E2E Testing**: Run full pytest suite, E2E test on `samples/simple_pid.pdf` + `samples/simple_io_list.xlsx` and `samples/real_pid.pdf`, acceptance JS test, and `ui` production build.
10. **Phase 11 — Documentation & Final Delivery**: Update `README.md`, `IMPLEMENTATION_STATUS.md`, `API_CONTRACT.md`, `TEST_REPORT.md`, and verify live UI + API servers.

