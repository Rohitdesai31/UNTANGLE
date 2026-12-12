# UNTANGLE — API Contract

Base URL (local): `http://127.0.0.1:8000`

All job-scoped endpoints validate `job_id` against `^[A-Za-z0-9][A-Za-z0-9_-]{0,127}$` and return `400 Bad Request` on invalid/path-traversal identifiers or `404 Not Found` when the job does not exist.

---

## Health

### `GET /health`
- **Response `200`**: `{"status": "ok", "project": "UNTANGLE"}`

---

## Jobs & Processing Lifecycle

### `POST /api/jobs`
- **Response `201`**: `Job` (`id`, `status="created"`, `message`, `stage="created"`, `created_at`, `updated_at`)

### `POST /api/jobs/{job_id}/upload`
- **Body (`multipart/form-data`)**:
  - `pid_file`: `.pdf` (non-empty, valid `%PDF-`, unencrypted, ≥ 1 page, max 50 MB)
  - `io_file`: `.xlsx` or `.xls` (readable Excel workbook with columns, max 10 MB)
- **Response `201`**: `{"message": "Files uploaded successfully.", "files": {"job_id", "pid_file": {...}, "io_file": {...}}}`
- **Errors**: `400` on invalid extension, empty/corrupted/password-locked PDF, invalid Excel, or oversized file; `404` if job not found.

### `POST /api/jobs/{job_id}/process`
- Runs M1 → M2 → M3 synchronously and persists all artifacts.
- **Response `200`**:
  ```json
  {
    "job_id": "...",
    "status": "completed",
    "outputs": {
      "graph": "...",
      "graph_simple": "...",
      "mapping": "...",
      "sketch": "...",
      "audit": "...",
      "validation": "..."
    },
    "summary": {
      "graph_nodes": 6,
      "graph_edges": 3,
      "simplified_nodes": 6,
      "simplified_edges": 3,
      "mapping_count": 6,
      "io_coverage": 66.67,
      "status": "FAIL",
      "topology_valid": false,
      "unresolved_process_connections": 4,
      "partial_output": true
    }
  }
  ```
- **Errors**: `500` on stage failure (writes `data/outputs/{job_id}/error.json` with `job_id`, `stage`, `message`, and updates job status to `"failed"`).

### `POST /api/jobs/{job_id}/process-async`
- Schedules M1 → M2 → M3 in a FastAPI `BackgroundTasks` worker so the UI never blocks or times out.
- **Response `202`**: `{"job_id": "...", "status": "processing", "message": "UNTANGLE processing started in background."}`

### `GET /api/jobs/{job_id}/status`
- **Response `200`**: `Job` (`id`, `status`, `message`, `stage`, `error`, `created_at`, `updated_at`, `partial_output`)
- Status values: `created`, `uploaded`, `processing`, `completed`, `failed`.

### `GET /api/jobs/{job_id}/error`
- **Response `200`**: `{"job_id": "...", "stage": "...", "message": "..."}` (when `error.json` exists; `404` otherwise).

---

## Analysis & Drawing Endpoints

### `GET /api/jobs/{job_id}/analysis`
- **Response `200`**:
  ```json
  {
    "job_id": "...",
    "symbols": [...],
    "ocr": [...],
    "lines": [...],
    "associations": [...],
    "line_counts": {"total": 14, "process": 4, "instrument": 2, "unknown": 8}
  }
  ```
- **Errors**: `404` if P&ID missing; `409 Conflict` if `symbols.json`, `ocr.json`, or `lines.json` are missing or invalid JSON (never returns empty arrays to mask failed M1 runs).

### `GET /api/jobs/{job_id}/analysis/page/{page_number}`
- **Response `200`**:
  - `width`, `height`: rendered PNG image pixel dimensions (matching M1 detection coordinates at 2× scale)
  - `pdf_width`, `pdf_height`, `scale`: source PDF dimensions and render scale (`2`)
  - `page_number`, `page_count`, `image_url`

### `GET /api/jobs/{job_id}/analysis/page/{page_number}/image`
- **Response `200`**: `image/png` (`page_{page_number}.png` at 2× scale).

---

## Results & Downloads

### `GET /api/jobs/{job_id}/results`
- Validates `error.json` absence, mandatory M1 files (when `pid.pdf` exists), and all 5 final output files (`graph.json`, `graph_simple.json`, `mapping.json`, `audit.json`, `sketch.svg`).
- **Response `200`**: `{"job_id": "...", "status": "completed", "results": {"graph", "graph_simple", "mapping", "audit", "sketch_path"}}`
- **Errors**: `404` if output directory missing; `409` if failed or missing mandatory M1/M3 files.

### Download Endpoints
- `GET /api/jobs/{job_id}/sketch` → `image/svg+xml` (`UNTANGLE_Simplified_Sketch.svg`)
- `GET /api/jobs/{job_id}/pid` → `application/pdf` (`pid.pdf`)
- `GET /api/jobs/{job_id}/audit` → `application/json` (`audit.json`)
- `GET /api/jobs/{job_id}/graph` → `application/json` (`graph.json`)
- `GET /api/jobs/{job_id}/graph-simple` → `application/json` (`graph_simple.json`)
- `GET /api/jobs/{job_id}/mapping` → `application/json` (`mapping.json`)

---

## Corrections

### `GET /api/jobs/{job_id}/corrections`
- **Response `200`**: `{"job_id": "...", "corrections": [...]}`

### `POST /api/jobs/{job_id}/corrections`
- **Body**: `{"original_id": "SYM-001", "field": "tag", "value": "P-101A"}`
- **Response `201`**: `{"message": "Correction saved successfully.", "job_id": "...", "correction": {...}}`

