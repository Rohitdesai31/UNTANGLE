# Project UNTANGLE

**AI-assisted P&ID understanding, topology validation, IO list auditing, and simplified process sketch generation.**

**Customer P&ID + IO List → AI-Based Analysis → Simplified P&ID Sketch + Detection Results + IO Audit Report**

---

## Features

- **P&ID Vision (`m1_vision/`)**: Converts PDF/image P&IDs to 2× rendered PNG pages, detects 8 equipment/instrument classes via YOLOv8 (`models/best.pt`), extracts text and tags via EasyOCR, reconstructs split tags, detects orthogonal piping/signal lines, and associates line endpoints and T-junction/L-bend connections.
- **Process Topology (`m2_topology/`)**: Builds a directed NetworkX graph from validated M1 equipment, instrument, and multi-segment line associations; determines flow direction; detects T/X junctions and duty/standby pump patterns; and validates topology without fabricating missing connections.
- **Simplification & Sketch (`m3_simplify/`)**: Preserves IO tags, major equipment, and validated connections; lays out equipment left-to-right with instrumentation below; routes orthogonal non-overlapping edges; generates interactive XML-safe SVG sketches (`sketch.svg`) and element mappings (`mapping.json`); and creates a detailed IO & topology audit (`audit.json`).
- **Platform API & React UI (`api/`, `ui/`)**: FastAPI REST backend with persistent JSON job storage (`data/jobs/`), non-blocking async processing, React/Vite interactive viewers (`PidViewer` for Customer Process Drawing with aligned pixel overlays + `SketchViewer` for Simplified Process Sketch), traceability table, audit panel, and file downloads.

---

## Architecture & Folder Structure

```text
Untangle/
├── api/                  # FastAPI application, routes, and orchestration services (M4)
│   ├── main.py
│   ├── routes/           # jobs, upload, results, analysis, corrections
│   └── services/         # job_service, upload_service, m1_service, pipeline_service, validation_service
├── m1_vision/            # PDF rendering, YOLO detection, EasyOCR, line detection, IO parser (M1)
├── m2_topology/          # NetworkX graph builder, flow direction, junctions, pump patterns, validator (M2)
├── m3_simplify/          # Preservation, simplify, layout, routing, SVG generator, audit (M3)
├── shared/               # Canonical Pydantic schemas, enums, and constants
├── ui/                   # React 19 + Vite 7 + Bootstrap 5 SPA
├── models/best.pt        # Trained YOLOv8 weights (8 P&ID symbol classes)
├── samples/              # Sample P&IDs and IO list (simple_pid.pdf, real_pid.pdf, simple_io_list.xlsx)
├── fixtures/             # Canonical contract JSON/SVG fixtures
├── data/                 # Runtime storage (uploads, intermediate, outputs, jobs)
├── tests/                # Pytest backend & integration suite
├── Dockerfile
└── docker-compose.yml
```

---

## Technology Stack

- **Frontend:** React 19, Vite 7, Bootstrap 5, JavaScript
- **Backend:** Python 3.12, FastAPI, Uvicorn, Pydantic v2
- **AI / Computer Vision:** Ultralytics YOLOv8, EasyOCR, PyMuPDF (`pymupdf`), OpenCV, Pillow
- **Graph & Data:** NetworkX, Pandas, OpenPyXL
- **Testing & Packaging:** Pytest, HTTPX, Node.js acceptance tests, Docker & Docker Compose

---

## Environment Configuration

Copy `.env.example` if customizing environment variables:

- `APP_ENV`: `development` (default)
- `API_HOST`: `127.0.0.1`
- `API_PORT`: `8000`
- `CORS_ORIGINS`: comma-separated allowed origins (defaults to `http://localhost:5173,http://127.0.0.1:5173`)
- `YOLO_CONFIG_DIR`: writable config directory for Ultralytics (auto-falls back to system temp if `%APPDATA%` is restricted)
- `VITE_API_BASE_URL` (in `ui/`): defaults to `http://127.0.0.1:8000/api`

---

## Local Development Commands

### 1. Backend Setup & Run
```powershell
# Using existing virtual environment (.venv)
.\.venv\Scripts\python.exe -m pip install -r requirements.txt

# Start FastAPI backend
.\.venv\Scripts\python.exe -m uvicorn api.main:app --host 127.0.0.1 --port 8000
```
*(On Windows systems where `.venv\Scripts\uvicorn.exe` or optional `ujson` DLL is blocked by Application Control, start with `.\.venv\Scripts\python.exe -c "import sys; sys.modules['ujson'] = None; import uvicorn; uvicorn.run('api.main:app', host='127.0.0.1', port=8000)"`.)*

### 2. Frontend Setup & Run
```powershell
cd ui
npm install
npm.cmd run dev
```
Open `http://localhost:5173` in your browser.

---

## Docker Commands

```powershell
# Build and start the API service with host ./data volume mount
docker compose up --build -d

# View logs
docker compose logs -f api

# Stop container
docker compose down
```

---

## Processing Workflow

1. **Create Job** (`POST /api/jobs`) → `status: "created"`
2. **Upload Files** (`POST /api/jobs/{job_id}/upload` with `pid_file` `.pdf` and `io_file` `.xlsx`/`.xls`) → validates PDF/Excel integrity → `status: "uploaded"`
3. **Process** (`POST /api/jobs/{job_id}/process-async` or `POST /api/jobs/{job_id}/process`) →
   - **M1 (`vision`, `ocr`)**: renders 2× PNGs, runs cached YOLO `models/best.pt`, EasyOCR, IO Excel parser, tag association, and orthogonal line + T-junction/L-bend detection (`pages.json`, `symbols.json`, `ocr.json`, `lines.json`, `associations.json`, `io_list.json`).
   - **M2 (`topology`)**: builds directed NetworkX graph (`graph.json`), infers flow direction, detects junctions/pump patterns, validates topology (`validation.json`).
   - **M3 (`simplification`, `validation`)**: marks preserved nodes/edges, builds `graph_simple.json`, lays out and routes orthogonal edges, renders `sketch.svg` and `mapping.json`, generates `audit.json`.
4. **Inspect & Download**: view Customer Process Drawing (`PidViewer`) and Simplified Process Sketch (`SketchViewer`), review IO table and Audit Report, and download SVG/CSV/JSON outputs.

---

## Testing Instructions

```powershell
# Run full backend + integration test suite
.\.venv\Scripts\python.exe -m pytest -v

# Run frontend production build
cd ui; npm.cmd run build

# Run frontend acceptance checks
node test_features_acceptance.js

# Validate canonical fixture schemas
.\.venv\Scripts\python.exe -m scripts.validate_fixtures
```

---

## Troubleshooting & Known Limitations

- **YOLO Symbol Coverage on Synthetic PDFs**: `models/best.pt` was trained on P&ID symbol drawings and detects 6 of 8 symbols on synthetic `samples/simple_pid.pdf` (missing plain-rectangle `TK-101` and simple-X `FCV-101`). Per engineering integrity rules, UNTANGLE does not fabricate missed detections; lines whose second endpoint symbol was not detected remain explicitly reported under `unresolved_process_lines`.
- **Legacy `.xls` Files**: Pandas requires `xlrd` if reading legacy binary `.xls` workbooks; `.xlsx` works out-of-the-box via `openpyxl`.
- **CPU Inference Latency**: EasyOCR + YOLO run on CPU when CUDA is unavailable (~30–60s first run due to EasyOCR model initialization; subsequent YOLO calls reuse the cached model).
- **Related Docs**: See [PROJECT_AUDIT.md](file:///d:/Untangle/PROJECT_AUDIT.md), [API_CONTRACT.md](file:///d:/Untangle/API_CONTRACT.md), [IMPLEMENTATION_STATUS.md](file:///d:/Untangle/IMPLEMENTATION_STATUS.md), and [TEST_REPORT.md](file:///d:/Untangle/TEST_REPORT.md).
