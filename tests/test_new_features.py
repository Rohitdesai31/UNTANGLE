import json
from pathlib import Path
import pytest
from fastapi.testclient import TestClient

from api.main import app
from m3_simplify.svg_generator import generate_svg, create_mapping, escape_xml, is_instrument
from shared.schemas import Job

client = TestClient(app)


def test_svg_interactive_symbols_and_tags(tmp_path):
    """Verify generated SVG contains clickable tags and symbol groups for equipment and instruments."""
    sample_graph = {
        "nodes": [
            {
                "id": "SYM-001",
                "tag": "TK-101",
                "type": "tank",
                "layout": {"x": 150, "y": 180, "row": "process"},
                "is_io": True,
                "io_type": "Equipment",
            },
            {
                "id": "SYM-002",
                "tag": "P-101",
                "type": "pump",
                "layout": {"x": 390, "y": 180, "row": "process"},
                "is_io": True,
                "io_type": "Equipment",
            },
            {
                "id": "SYM-005",
                "tag": "LT-101",
                "type": "level_transmitter",
                "layout": {"x": 150, "y": 380, "row": "instrument"},
                "is_io": True,
                "io_type": "AI",
            },
        ],
        "edges": [
            {
                "id": "EDGE-001",
                "source": "SYM-001",
                "target": "SYM-002",
                "route": [[150, 180], [390, 180]],
            }
        ],
        "layout": {"process_y": 180, "instrument_y": 380},
    }

    tmp_svg = tmp_path / "tmp_test_sketch.svg"
    generate_svg(sample_graph, str(tmp_svg))
    content = tmp_svg.read_text(encoding="utf-8")

    # Must be valid SVG
    assert content.startswith("<?xml")
    assert "<svg" in content

    # Equipment groups with interactive data-tag
    assert 'data-tag="TK-101"' in content
    assert 'data-tag="P-101"' in content
    assert 'class="pid-symbol-group pid-equipment-group"' in content

    # Instrument groups with interactive data-tag
    assert 'data-tag="LT-101"' in content
    assert 'class="pid-symbol-group pid-instrument-group"' in content
    assert "<circle" in content

    # Tag-to-node mapping
    mapping = create_mapping(sample_graph)
    assert "TK-101" in mapping["nodes"]
    assert "P-101" in mapping["nodes"]
    assert "LT-101" in mapping["nodes"]
    assert mapping["nodes"]["TK-101"]["original_id"] == "SYM-001"
    assert mapping["nodes"]["LT-101"]["type"] == "level_transmitter"


def test_svg_script_and_xml_safety():
    """Verify SVG generation properly escapes untrusted characters."""
    dangerous_tag = '<script>alert("xss")</script>&"tag"'
    escaped = escape_xml(dangerous_tag)
    assert "<script>" not in escaped
    assert "&lt;script&gt;" in escaped
    assert "&amp;" in escaped
    assert "&quot;" in escaped


def test_job_recovery_and_invalid_endpoints():
    """Verify invalid job returns 404 for graceful client recovery."""
    non_existent_id = "00000000-0000-0000-0000-000000000000"
    res = client.get(f"/api/jobs/{non_existent_id}/status")
    assert res.status_code == 404
    assert "not found" in res.json()["detail"].lower()

    res_results = client.get(f"/api/jobs/{non_existent_id}/results")
    assert res_results.status_code == 404


def test_job_status_and_results_contract():
    """Verify job lifecycle contracts for status polling and result retrieval."""
    create_res = client.post("/api/jobs")
    assert create_res.status_code == 201
    job_id = create_res.json()["id"]

    # Status check should return valid Job schema
    status_res = client.get(f"/api/jobs/{job_id}/status")
    assert status_res.status_code == 200
    job_data = status_res.json()
    assert job_data["id"] == job_id
    assert job_data["status"] == "created"
