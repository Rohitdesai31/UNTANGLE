
from m2_topology.graph_builder import build_edges
from m2_topology.graph_builder import build_graph

def test_unknown_lines_do_not_create_process_edges():
    lines = [
        {
            "id": "L1",
            "points": [[100, 100], [200, 100]],
            "line_type": "unknown",
            "page": 1,
        }
    ]
    associations = [
        {
            "source_id": "L1",
            "target_id": "A",
            "relation": "connects_from",
        },
        {
            "source_id": "L1",
            "target_id": "B",
            "relation": "connects_to",
        },
    ]

    edges, unresolved, _ = build_edges(lines, associations, {"A", "B"})

    assert edges == []
    assert unresolved == []


def test_process_line_with_missing_endpoint_is_unresolved():
    lines = [
        {
            "id": "L1",
            "points": [[100, 100], [200, 100]],
            "line_type": "process",
            "page": 1,
        }
    ]
    associations = [
        {
            "source_id": "L1",
            "target_id": "A",
            "relation": "connects_from",
        }
    ]

    edges, unresolved, _ = build_edges(lines, associations, {"A", "B"})

    assert edges == []
    assert unresolved == ["L1"]


def test_process_edge_requires_two_valid_endpoints():
    lines = [
        {
            "id": "L1",
            "points": [[100, 100], [200, 100]],
            "line_type": "process",
            "confidence": 0.98,
            "page": 1,
        }
    ]
    associations = [
        {
            "source_id": "L1",
            "target_id": "A",
            "relation": "connects_from",
        },
        {
            "source_id": "L1",
            "target_id": "B",
            "relation": "connects_to",
        },
    ]

    edges, unresolved, _ = build_edges(lines, associations, {"A", "B"})

    assert len(edges) == 1
    assert edges[0]["source"] == "A"
    assert edges[0]["target"] == "B"
    assert edges[0]["line_id"] == "L1"
    assert unresolved == []


def test_process_line_with_nonexistent_endpoint_is_unresolved():
    lines = [
        {
            "id": "L1",
            "points": [[100, 100], [200, 100]],
            "line_type": "process",
            "page": 1,
        }
    ]
    associations = [
        {
            "source_id": "L1",
            "target_id": "A",
            "relation": "connects_from",
        },
        {
            "source_id": "L1",
            "target_id": "MISSING",
            "relation": "connects_to",
        },
    ]

    edges, unresolved, _ = build_edges(lines, associations, {"A", "B"})

    assert edges == []
    assert unresolved == ["L1"]


def test_graph_metadata_reports_unclassified_lines():
    graph = build_graph(
        symbols=[
            {
                "id": "A",
                "class_name": "pump",
                "tag": "P-101",
                "bbox": [10, 10, 30, 30],
                "confidence": 0.9,
                "page": 1,
            }
        ],
        lines=[
            {
                "id": "L-UNKNOWN",
                "points": [[40, 20], [100, 20]],
                "line_type": "unknown",
                "confidence": 0.5,
                "page": 1,
            }
        ],
        associations=[],
        io_list=[],
    )

    assert graph["edges"] == []
    assert graph["metadata"]["edge_count"] == 0
    assert graph["metadata"]["unclassified_lines"] == [
        "L-UNKNOWN"
    ]
