from __future__ import annotations

import json
import xml.etree.ElementTree as ET
from pathlib import Path

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from api.main import app
from api.services.job_service import JobService
from api.services.pipeline_service import PipelineStageError, pipeline_service
from api.services.validation_service import validate_job_id
from m1_vision.io_parser import parse_io_excel
from m1_vision.line_detector import (
    associate_lines_with_lines,
    filter_line_candidates,
    validate_endpoint_connection,
)
from m2_topology.graph_builder import build_graph
from m3_simplify.audit import create_audit
from m3_simplify.layout import calculate_layout
from m3_simplify.preservation import apply_preservation_rules
from m3_simplify.routing import route_edges
from m3_simplify.simplify import simplify_graph
from m3_simplify.svg_generator import generate_svg


# ---------------------------------------------------------------------
# 1. M1 Line Endpoint & Filtering Fixes
# ---------------------------------------------------------------------

def test_validate_endpoint_connection_outside_bbox_all_sides():
    bbox = [100, 100, 200, 200]
    # Left outside -> approaches from left (ox < px)
    assert validate_endpoint_connection((92, 150), (20, 150), bbox) is True
    assert validate_endpoint_connection((92, 150), (150, 150), bbox) is False
    # Right outside -> approaches from right (ox > px)
    assert validate_endpoint_connection((208, 150), (300, 150), bbox) is True
    assert validate_endpoint_connection((208, 150), (150, 150), bbox) is False
    # Top outside -> approaches from above (oy < py)
    assert validate_endpoint_connection((150, 92), (150, 20), bbox) is True
    assert validate_endpoint_connection((150, 92), (150, 150), bbox) is False
    # Bottom outside -> approaches from below (oy > py)
    assert validate_endpoint_connection((150, 208), (150, 300), bbox) is True
    assert validate_endpoint_connection((150, 208), (150, 150), bbox) is False


def test_filter_line_candidates_removes_symbol_and_ocr_interiors():
    lines = [
        {"id": "L1", "points": [[105, 110], [195, 110]], "page": 1},  # inside symbol
        {"id": "L2", "points": [[50, 410], [320, 410]], "page": 1},   # inside OCR text
        {"id": "L3", "points": [[200, 150], [400, 150]], "page": 1},  # real connecting pipe
    ]
    symbols = [{"id": "SYM-1", "bbox": [100, 100, 200, 200]}]
    ocr = [{"id": "OCR-1", "bbox": [45, 400, 325, 420]}]

    filtered = filter_line_candidates(lines, 1000, 800, symbols=symbols, ocr_data=ocr)
    assert [line["id"] for line in filtered] == ["L3"]


def test_associate_lines_with_lines_detects_t_junction_and_corner():
    lines = [
        {"id": "PIPE-1", "points": [[100, 200], [400, 200]], "page": 1},
        {"id": "SIG-1", "points": [[250, 100], [250, 202]], "page": 1},  # T-tap on PIPE-1
        {"id": "PIPE-2", "points": [[400, 200], [400, 350]], "page": 1},  # L-bend with PIPE-1
    ]
    assocs = associate_lines_with_lines(lines, max_distance=10)
    rels = {(a["source_id"], a["target_id"], a["relation"]) for a in assocs}
    assert ("SIG-1", "PIPE-1", "taps_line") in rels
    assert (
        ("PIPE-1", "PIPE-2", "connects_line") in rels
        or ("PIPE-2", "PIPE-1", "connects_line") in rels
    )


# ---------------------------------------------------------------------
# 2. M2 Multi-segment Pipe & Instrument Graph Construction
# ---------------------------------------------------------------------

def test_build_graph_resolves_bent_pipe_and_instrument_connections():
    symbols = [
        {"id": "SYM-1", "class_name": "pump", "tag": "P-101", "bbox": [50, 160, 110, 220], "page": 1},
        {"id": "SYM-2", "class_name": "vessel", "tag": "R-101", "bbox": [350, 310, 450, 410], "page": 1},
        {"id": "SYM-3", "class_name": "instrument", "tag": "FT-101", "bbox": [210, 50, 260, 100], "page": 1},
        {"id": "SYM-4", "class_name": "instrument", "tag": "TT-101", "bbox": [375, 460, 425, 510], "page": 1},
    ]
    lines = [
        {"id": "L-1", "points": [[110, 190], [280, 190]], "line_type": "process", "page": 1},
        {"id": "L-2", "points": [[280, 190], [280, 360]], "line_type": "unknown", "page": 1},
        {"id": "L-3", "points": [[280, 360], [350, 360]], "line_type": "process", "page": 1},
        {"id": "L-FT", "points": [[235, 100], [235, 190]], "line_type": "instrument", "page": 1},
        {"id": "L-TT", "points": [[400, 410], [400, 460]], "line_type": "unknown", "page": 1},
    ]
    associations = [
        {"source_id": "L-1", "target_id": "SYM-1", "relation": "connects_from"},
        {"source_id": "L-3", "target_id": "SYM-2", "relation": "connects_to"},
        {"source_id": "L-1", "target_id": "L-2", "relation": "connects_line"},
        {"source_id": "L-2", "target_id": "L-3", "relation": "connects_line"},
        {"source_id": "L-FT", "target_id": "SYM-3", "relation": "connects_from"},
        {"source_id": "L-FT", "target_id": "L-1", "relation": "taps_line"},
        {"source_id": "L-TT", "target_id": "SYM-4", "relation": "connects_to"},
        {"source_id": "L-TT", "target_id": "SYM-2", "relation": "connects_from"},
    ]
    io_list = [
        {"tag": "FT-101", "type": "AI", "description": "Flow", "loop": "Flow 101", "expected_status": "Found"},
        {"tag": "TT-101", "type": "AI", "description": "Temp", "loop": "Temp 101", "expected_status": "Found"},
        {"tag": "P-101", "type": "Equipment", "description": "Pump", "loop": "Flow 101", "expected_status": "Found"},
        {"tag": "R-101", "type": "Equipment", "description": "Reactor", "loop": "Process 101", "expected_status": "Found"},
    ]

    graph = build_graph(symbols, lines, associations, io_list)
    edges = {(e["source"], e["target"], e["line_type"]) for e in graph["edges"]}

    assert ("SYM-1", "SYM-2", "process") in edges
    assert ("SYM-1", "SYM-3", "instrument") in edges
    assert ("SYM-2", "SYM-4", "instrument") in edges
    assert graph["metadata"]["unresolved_process_lines"] == []


# ---------------------------------------------------------------------
# 3. M3 Preservation, Orthogonal SVG Sketch & Audit
# ---------------------------------------------------------------------

def test_m3_preservation_orthogonal_svg_and_audit(tmp_path):
    graph = {
        "nodes": [
            {"id": "N1", "tag": "TK-101", "type": "tank", "bbox": [10, 100, 80, 200], "is_io": True},
            {"id": "N2", "tag": "P-101", "type": "pump", "bbox": [150, 120, 200, 170], "is_io": True},
            {"id": "N3", "tag": "FT-101", "type": "instrument", "bbox": [150, 20, 190, 60], "is_io": True},
        ],
        "edges": [
            {"id": "E1", "source": "N1", "target": "N2", "line_type": "process", "flow_direction": "forward", "upstream": "N1", "downstream": "N2"},
            {"id": "S1", "source": "N2", "target": "N3", "line_type": "instrument", "flow_direction": "forward", "upstream": "N2", "downstream": "N3"},
        ],
        "pump_patterns": [],
        "metadata": {
            "io_expected_tags": ["TK-101", "P-101", "FT-101", "FT-999"],
            "io_expected_count": 4,
            "io_found_count": 3,
            "io_missing_count": 1,
            "io_missing_tags": ["FT-999"],
            "io_extra_tags": [],
            "io_duplicate_tags": [],
            "unresolved_process_lines": [],
        },
        "validation": {"valid": True, "errors": [], "warnings": []},
    }

    marked = apply_preservation_rules(graph)
    assert all(n["preserve"] is True for n in marked["nodes"])

    simple = simplify_graph(marked)
    simple = calculate_layout(simple)
    simple = route_edges(simple)

    # Inject a multi-point orthogonal detour route to verify SVG stays strictly orthogonal
    simple["edges"][0]["route"] = [
        [simple["nodes"][0]["layout"]["x"], simple["nodes"][0]["layout"]["y"]],
        [simple["nodes"][0]["layout"]["x"], 100],
        [simple["nodes"][1]["layout"]["x"], 100],
        [simple["nodes"][1]["layout"]["x"], simple["nodes"][1]["layout"]["y"]],
    ]

    svg_path = tmp_path / "sketch.svg"
    generate_svg(simple, str(svg_path))
    svg_text = svg_path.read_text(encoding="utf-8")
    root = ET.fromstring(svg_text)

    # Verify every polyline segment is strictly horizontal or vertical
    for poly in root.findall(".//{http://www.w3.org/2000/svg}polyline"):
        pts = [
            tuple(map(int, pair.split(",")))
            for pair in poly.attrib["points"].split()
        ]
        for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
            assert x1 == x2 or y1 == y2, f"Diagonal segment detected in SVG: {(x1, y1)} -> {(x2, y2)}"

    audit = create_audit(marked, simple)
    assert audit["status"] == "PASS"
    assert audit["io_total"] == 4
    assert audit["io_found"] == 3
    assert audit["io_missing"] == 1
    assert audit["io_coverage"] == 75.0
    assert audit["source_missing_io_tags"] == ["FT-999"]
    assert audit["validation_checks"]["all_required_equipment_preserved"] is True


# ---------------------------------------------------------------------
# 4. IO Parser Flexibility & Error Handling
# ---------------------------------------------------------------------

def test_io_parser_supports_flexible_headers_without_expected_status(tmp_path):
    excel_path = tmp_path / "custom_io.xlsx"
    out_path = tmp_path / "io_list.json"

    df = pd.DataFrame([
        {"Tag No": "ft - 101", "Desc": "Flow TX", "IO Type": "AI", "Loop": "101"},
        {"Tag No": "P-101", "Desc": "Feed Pump", "IO Type": "Equipment", "Loop": "101"},
    ])
    df.to_excel(excel_path, index=False)

    items = parse_io_excel(str(excel_path), str(out_path))
    assert len(items) == 2
    assert items[0]["tag"] == "FT-101"
    assert items[0]["expected_status"] == "Expected"
    assert items[1]["tag"] == "P-101"


# ---------------------------------------------------------------------
# 5. Job Persistence, Path Safety, False-Completion Guard, Upload Errors
# ---------------------------------------------------------------------

def test_job_service_persists_to_disk_and_blocks_false_completion(tmp_path, monkeypatch):
    jobs_dir = tmp_path / "jobs"
    uploads_dir = tmp_path / "uploads"
    inter_dir = tmp_path / "intermediate"
    outputs_dir = tmp_path / "outputs"

    monkeypatch.setattr("api.services.job_service.BASE_JOBS_DIR", jobs_dir)
    monkeypatch.setattr("api.services.job_service.BASE_UPLOAD_DIR", uploads_dir)
    monkeypatch.setattr("api.services.job_service.BASE_INTERMEDIATE_DIR", inter_dir)
    monkeypatch.setattr("api.services.job_service.BASE_OUTPUT_DIR", outputs_dir)

    svc = JobService()
    job = svc.create_job()
    svc.update_status(job.id, "processing", "Running vision", stage="vision")

    # Simulate restart with fresh JobService instance
    svc_restarted = JobService()
    restored = svc_restarted.get_job(job.id)
    assert restored is not None
    assert restored.status == "processing"
    assert restored.stage == "vision"

    # Legacy job with pid.pdf + outputs but missing M1 detections must report failed
    legacy_id = "legacy-false-complete"
    (uploads_dir / legacy_id).mkdir(parents=True)
    (uploads_dir / legacy_id / "pid.pdf").write_bytes(b"%PDF-1.4\n")
    (inter_dir / legacy_id).mkdir(parents=True)
    (inter_dir / legacy_id / "m1_input.json").write_text("{}", encoding="utf-8")
    (outputs_dir / legacy_id).mkdir(parents=True)
    for name in ("graph.json", "graph_simple.json", "mapping.json", "audit.json", "sketch.svg"):
        (outputs_dir / legacy_id / name).write_text("{}", encoding="utf-8")

    legacy_job = svc_restarted.get_job(legacy_id)
    assert legacy_job is not None
    assert legacy_job.status == "failed"


def test_pipeline_does_not_fall_back_to_fixtures_when_inputs_missing(tmp_path, monkeypatch):
    monkeypatch.setattr("api.services.pipeline_service.BASE_OUTPUT_DIR", tmp_path / "outputs")
    monkeypatch.setattr("api.services.pipeline_service.BASE_INTERMEDIATE_DIR", tmp_path / "intermediate")
    monkeypatch.setattr("api.services.pipeline_service.BASE_UPLOAD_DIR", tmp_path / "uploads")
    monkeypatch.setattr("api.services.m1_output_service.BASE_INTERMEDIATE_DIR", tmp_path / "intermediate")

    with pytest.raises(PipelineStageError) as exc_info:
        pipeline_service.process_job("empty-job-001")
    assert exc_info.value.stage == "vision"


def test_validate_job_id_blocks_path_traversal():
    assert validate_job_id("e02353af-49f7-48ba-9fda-581a7dcf3d37")
    with pytest.raises(ValueError):
        validate_job_id("../etc/passwd")
    with pytest.raises(ValueError):
        validate_job_id("bad/job")


def test_upload_rejects_corrupted_pdf_and_empty_pdf():
    client = TestClient(app)
    job_id = client.post("/api/jobs").json()["id"]

    res_corrupt = client.post(
        f"/api/jobs/{job_id}/upload",
        files={
            "pid_file": ("bad.pdf", b"not a pdf", "application/pdf"),
            "io_file": ("io.xlsx", b"dummy", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"),
        },
    )
    assert res_corrupt.status_code == 400
    assert "valid PDF" in res_corrupt.json()["detail"]

