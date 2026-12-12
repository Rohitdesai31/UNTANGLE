# UNTANGLE — Test Report

**Date:** 2026-12-12  
**Environment:** Windows, Python 3.12.10 (`d:\Untangle\.venv`), Node.js, Vite 7.3.7

---

## Summary

| Suite / Check | Command | Total | Passed | Failed | Skipped | Status |
|---|---|---|---|---|---|---|
| Full Pytest Suite | `.\.venv\Scripts\python.exe -c "import sys; sys.modules['ujson'] = None; import pytest; raise SystemExit(pytest.main(['-v']))"` | 69 | 69 | 0 | 0 | PASS |
| Frontend Production Build | `Set-Location ui; npm.cmd run build` | 1 | 1 | 0 | 0 | PASS |
| Acceptance Criteria JS Suite | `node test_features_acceptance.js` | 8 | 8 | 0 | 0 | PASS |
| Fixture Schema Validation | `.\.venv\Scripts\python.exe -m scripts.validate_fixtures` | 10 | 10 | 0 | 0 | PASS |
| Live HTTP E2E Workflow | Upload → Async Process → Poll → Analysis → Page → Results → 5 Downloads against `http://127.0.0.1:8000` & `http://localhost:5173` | 1 | 1 | 0 | 0 | PASS |
| Reference Job Regression (`e02353af` & `b5126511`) | Verified via `TestClient` against `api.main:app` | 2 | 2 | 0 | 0 | PASS |

---

## Key Verified Results

1. **Pytest (`69 passed in 110.84s`)**:
   - Covered `test_junction_detection.py` (4), `test_pump_patterns.py` (1), `tests/test_api.py` (11 including full YOLO+EasyOCR E2E `test_complete_fixture_pipeline`), `tests/test_association.py` (4), `tests/test_comprehensive_fixes.py` (10), `tests/test_error_handling.py` (1), `tests/test_graph.py` (5), `tests/test_line_classification.py` (4), `tests/test_m1_integration.py` (1), `tests/test_new_features.py` (4), `tests/test_ocr.py` (1), `tests/test_pipeline.py` (2), `tests/test_shared_contract.py` (2), `tests/test_simplification.py` (1), `tests/test_topology.py` (9), `tests/test_validation.py` (8), `tests/test_vision.py` (1).
2. **Live E2E HTTP Workflow (`2dacedb2-b1fd-4c3f-91b4-3191ddadc9a6`)**:
   - `GET /health` → `200 {"status": "ok", "project": "UNTANGLE"}`
   - `GET http://localhost:5173/` → `200`
   - `POST /api/jobs` → `201`
   - `POST /api/jobs/{id}/upload` (`samples/simple_pid.pdf` + `samples/simple_io_list.xlsx`) → `201`
   - `POST /api/jobs/{id}/process-async` → `202`, polled to `completed`
   - `GET /api/jobs/{id}/analysis` → `6 symbols, 33 ocr, {'total': 14, 'process': 4, 'instrument': 2, 'unknown': 8}`
   - `GET /api/jobs/{id}/analysis/page/1` → `1684 x 1191` (`scale: 2`, matching M1 pixel coordinates)
   - `GET /api/jobs/{id}/results` → `3` validated edges (`SIG-001`, `SIG-002`, `SIG-003`), audit `FAIL`, `io_coverage: 66.67`, `source_missing_io_tags: ["FCV-101", "FT-999", "TK-101"]`
   - `GET /sketch`, `/audit`, `/graph`, `/graph-simple`, `/mapping` → all `200 OK`
3. **Reference Jobs**:
   - `e02353af-49f7-48ba-9fda-581a7dcf3d37` (missing `symbols.json`, `ocr.json`, `lines.json`): `/status` → `failed`, `/analysis` → `409 Conflict`, `/results` → `409 Conflict`.
   - `b5126511-6b54-47ae-9150-be7d01c5ad6a`: `/status` → `completed`, `/analysis` → `6 symbols, 33 ocr, 29 lines`, `/analysis/page/1` → `1684 x 1191`, `/results` → `200 completed`.

---

## Notes / Untested Outside Environment

- **Docker Desktop Container Build**: Docker daemon was not running (`//./pipe/dockerDesktopLinuxEngine` unavailable) during this session, so `docker compose up --build` was not executed live; `Dockerfile`, `docker-compose.yml`, and `.dockerignore` were reviewed and updated statically.

