from m1_vision.line_detector import classify_line_types


def test_equipment_association_classifies_process_line():
    lines = [{"id": "LINE-0001", "line_type": "unknown"}]
    associations = [
        {"source_id": "LINE-0001", "target_id": "SYM-001"}
    ]
    symbols = [{"id": "SYM-001", "class_name": "pump"}]

    result = classify_line_types(lines, associations, symbols)

    assert result[0]["line_type"] == "process"


def test_instrument_association_classifies_instrument_line():
    lines = [{"id": "LINE-0001", "line_type": "unknown"}]
    associations = [
        {"source_id": "LINE-0001", "target_id": "SYM-001"}
    ]
    symbols = [{"id": "SYM-001", "class_name": "transmitter"}]

    result = classify_line_types(lines, associations, symbols)

    assert result[0]["line_type"] == "instrument"


def test_line_without_associations_remains_unknown():
    lines = [{"id": "LINE-0001", "line_type": "unknown"}]

    result = classify_line_types(lines, [], [])

    assert result[0]["line_type"] == "unknown"
    assert result[0]["classification_reason"] == "no_symbol_endpoint_association"


def test_mixed_equipment_and_instrument_evidence_remains_unknown():
    lines = [{"id": "LINE-0001", "line_type": "unknown"}]
    associations = [
        {"source_id": "LINE-0001", "target_id": "SYM-001"},
        {"source_id": "LINE-0001", "target_id": "SYM-002"},
    ]
    symbols = [
        {"id": "SYM-001", "class_name": "pump"},
        {"id": "SYM-002", "class_name": "instrument"},
    ]

    result = classify_line_types(lines, associations, symbols)

    assert result[0]["line_type"] == "unknown"
    assert result[0]["classification_reason"] == "mixed_symbol_associations"
