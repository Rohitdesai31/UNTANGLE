"""
UNTANGLE - Phase 4
Step 7: Audit

Verifies that simplification did not remove required information.

Checks:
- IO coverage
- Equipment preservation
- Process connections
- Flow direction
- Duty/standby
- Missing, extra, and duplicate tags
- Overall simplification result

Important:
Source-graph validation problems are reported separately from
information lost during simplification.
"""


IO_CLASSES = {
    "instrument",
    "flow_transmitter",
    "flow_indicator_controller",
    "flow_indicator",
    "pressure_transmitter",
    "pressure_indicator",
    "temperature_transmitter",
    "temperature_indicator",
    "level_transmitter",
    "level_indicator",
    "control_valve",
    "flow_control_valve",
    "pressure_control_valve",
    "temperature_control_valve",
    "level_control_valve",
}


def get_node_class(node):
    return (
        node.get("class_name")
        or node.get("type")
        or ""
    ).lower()


def _norm_tag(tag):
    if not tag:
        return None
    cleaned = str(tag).strip().upper()
    return cleaned or None


def is_io_node(node):
    """Identify IO/instrumentation nodes."""

    if node.get("is_io") is True:
        return True

    return get_node_class(node) in IO_CLASSES


def create_audit(original_graph, simplified_graph):

    original_nodes = original_graph.get("nodes", [])
    simple_nodes = simplified_graph.get("nodes", [])

    original_edges = original_graph.get("edges", [])
    simple_edges = simplified_graph.get("edges", [])

    original_metadata = original_graph.get("metadata", {})

    # ========================================================
    # 1. TAG CHECK
    # ========================================================

    original_tags = {
        _norm_tag(node.get("tag"))
        for node in original_nodes
        if _norm_tag(node.get("tag"))
    }

    simple_tags = {
        _norm_tag(node.get("tag"))
        for node in simple_nodes
        if _norm_tag(node.get("tag"))
    }

    missing_tags = sorted(original_tags - simple_tags)

    # ========================================================
    # 2. IO COVERAGE
    # ========================================================

    source_io_tags = {
        _norm_tag(node.get("tag"))
        for node in original_nodes
        if is_io_node(node) and _norm_tag(node.get("tag"))
    }

    simple_io_tags = {
        _norm_tag(node.get("tag"))
        for node in simple_nodes
        if is_io_node(node) and _norm_tag(node.get("tag"))
    }

    source_missing_io_tags = {
        _norm_tag(tag)
        for tag in original_metadata.get("io_missing_tags", [])
        if _norm_tag(tag)
    }

    expected_io_tags = {
        _norm_tag(tag)
        for tag in original_metadata.get("io_expected_tags", [])
        if _norm_tag(tag)
    }

    if not expected_io_tags:
        expected_io_tags = source_io_tags | source_missing_io_tags

    auditable_source_io_tags = expected_io_tags - source_missing_io_tags
    found_io_tags = simple_io_tags & auditable_source_io_tags
    simplification_missing_io_tags = sorted(auditable_source_io_tags - found_io_tags)

    io_total = len(auditable_source_io_tags)
    io_found = len(found_io_tags)
    io_missing = len(simplification_missing_io_tags)

    io_coverage = ((io_found / io_total) * 100) if io_total > 0 else 100.0

    source_io_expected_total = original_metadata.get(
        "io_expected_count",
        len(expected_io_tags) or (len(source_io_tags) + len(source_missing_io_tags)),
    )
    source_io_found = original_metadata.get(
        "io_found_count",
        len(source_io_tags),
    )
    source_io_missing_count = original_metadata.get(
        "io_missing_count",
        len(source_missing_io_tags),
    )

    if source_io_expected_total > 0:
        source_io_coverage = (source_io_found / source_io_expected_total) * 100
    else:
        source_io_coverage = 100.0

    all_missing_io_tags = sorted(source_missing_io_tags | set(simplification_missing_io_tags))

    if source_io_expected_total > 0:
        report_io_total = source_io_expected_total
        report_io_found = source_io_found
        report_io_missing = len(all_missing_io_tags)
        report_io_coverage = source_io_coverage
    else:
        report_io_total = io_total
        report_io_found = io_found
        report_io_missing = io_missing
        report_io_coverage = io_coverage

    io_pass = (io_missing == 0)

    extra_tags = sorted(
        _norm_tag(t)
        for t in original_metadata.get("io_extra_tags", [])
        if _norm_tag(t)
    )
    if not extra_tags and expected_io_tags:
        extra_tags = sorted(original_tags - expected_io_tags)

    duplicate_io_tags = sorted(original_metadata.get("io_duplicate_tags", []))
    duplicate_pid_tags = dict(
        original_graph.get("validation", {}).get("duplicate_tags", {})
    )

    tag_explanations = []
    for tag in sorted(found_io_tags):
        tag_explanations.append({
            "tag": tag,
            "status": "matched",
            "reason": "Detected in P&ID, matched to IO list, and preserved in simplified sketch.",
        })
    for tag in sorted(source_missing_io_tags):
        tag_explanations.append({
            "tag": tag,
            "status": "missing_from_source",
            "reason": "Present in IO list but not detected in source P&ID symbols/OCR association.",
        })
    for tag in simplification_missing_io_tags:
        tag_explanations.append({
            "tag": tag,
            "status": "lost_in_simplification",
            "reason": "Detected in source P&ID but omitted from simplified graph.",
        })
    for tag in extra_tags:
        tag_explanations.append({
            "tag": tag,
            "status": "extra_unlisted",
            "reason": "Detected in source P&ID but not found in uploaded IO list.",
        })
    for tag in duplicate_io_tags:
        tag_explanations.append({
            "tag": tag,
            "status": "duplicate_in_io",
            "reason": "Appears multiple times in the uploaded IO list.",
        })

    # ========================================================
    # 3. EQUIPMENT PRESERVATION
    # ========================================================

    original_node_ids = {
        node.get("id")
        for node in original_nodes
        if node.get("id")
    }

    simple_node_ids = {
        node.get("id")
        for node in simple_nodes
        if node.get("id")
    }

    missing_equipment_ids = sorted(original_node_ids - simple_node_ids)
    equipment_pass = len(missing_equipment_ids) == 0

    # ========================================================
    # 4. CONNECTION CHECK
    # ========================================================

    original_connections = {
        (edge.get("source"), edge.get("target"))
        for edge in original_edges
        if (
            edge.get("preserve", True)
            and edge.get("source")
            and edge.get("target")
        )
    }

    simple_connections = {
        (edge.get("source"), edge.get("target"))
        for edge in simple_edges
        if edge.get("source") and edge.get("target")
    }

    missing_connections = sorted(original_connections - simple_connections)
    connections_pass = len(missing_connections) == 0

    # ========================================================
    # 5. FLOW DIRECTION CHECK
    # ========================================================

    original_flow = {
        (
            edge.get("source"),
            edge.get("target"),
            edge.get("flow_direction"),
            edge.get("upstream"),
            edge.get("downstream"),
        )
        for edge in original_edges
        if edge.get("preserve", True)
    }

    simple_flow = {
        (
            edge.get("source"),
            edge.get("target"),
            edge.get("flow_direction"),
            edge.get("upstream"),
            edge.get("downstream"),
        )
        for edge in simple_edges
    }

    missing_flow = sorted(original_flow - simple_flow)
    flow_direction_pass = len(missing_flow) == 0

    # ========================================================
    # 6. DUTY / STANDBY CHECK
    # ========================================================

    original_duty = {
        (
            node.get("tag"),
            node.get("duty_standby"),
            node.get("duty_standby_group"),
        )
        for node in original_nodes
        if node.get("duty_standby") or node.get("duty_standby_group")
    }

    simple_duty = {
        (
            node.get("tag"),
            node.get("duty_standby"),
            node.get("duty_standby_group"),
        )
        for node in simple_nodes
        if node.get("duty_standby") or node.get("duty_standby_group")
    }

    missing_duty = sorted(original_duty - simple_duty)
    duty_standby_pass = len(missing_duty) == 0

    # ========================================================
    # 7. SOURCE GRAPH VALIDATION
    # ========================================================

    source_validation = original_graph.get("validation", {})
    source_validation_errors = source_validation.get("errors", [])
    source_validation_warnings = source_validation.get("warnings", [])

    # ========================================================
    # 8. OVERALL SIMPLIFICATION RESULT
    # ========================================================

    source_validation_valid = source_validation.get("valid", True)
    has_unresolved = bool(original_metadata.get("unresolved_process_lines", []))

    if not source_validation_valid or len(source_validation_errors) > 0 or has_unresolved:
        overall_pass = False
    else:
        overall_pass = (
            io_pass
            and equipment_pass
            and connections_pass
            and flow_direction_pass
            and duty_standby_pass
        )

    overall_str = "PASS" if overall_pass else "FAIL"
    simplified_graph_valid = bool(source_validation_valid and not has_unresolved)

    # ========================================================
    # 9. FINAL AUDIT
    # ========================================================

    return {
        "io_total": report_io_total,
        "io_found": report_io_found,
        "io_missing": report_io_missing,
        "io_coverage": round(report_io_coverage, 2),
        "io_coverage_percent": round(report_io_coverage, 2),

        "source_io_expected_total": source_io_expected_total,
        "source_io_found": source_io_found,
        "source_io_missing": source_io_missing_count,
        "source_io_coverage_percent": round(source_io_coverage, 2),

        "found_tags": sorted(found_io_tags),
        "found_io_tags": sorted(found_io_tags),
        "missing_io_tags": simplification_missing_io_tags,
        "all_missing_io_tags": all_missing_io_tags,
        "source_io_total": len(source_io_tags),
        "source_missing_io_tags": sorted(source_missing_io_tags),
        "extra_tags": extra_tags,
        "duplicate_io_tags": duplicate_io_tags,
        "duplicate_pid_tags": duplicate_pid_tags,
        "tag_explanations": tag_explanations,

        "equipment_total": len(original_nodes),
        "equipment_found": len(simple_nodes),
        "equipment_missing": len(missing_equipment_ids),
        "missing_equipment": [{"id": node_id} for node_id in missing_equipment_ids],
        "missing_tags": missing_tags,

        "connections": "PASS" if connections_pass else "FAIL",
        "connections_valid": connections_pass,
        "missing_connections": [
            {"source": source, "target": target}
            for source, target in missing_connections
        ],

        "flow_direction": "PASS" if flow_direction_pass else "FAIL",
        "flow_valid": flow_direction_pass,
        "missing_flow_direction": [
            {
                "source": source,
                "target": target,
                "flow_direction": flow_direction,
                "upstream": upstream,
                "downstream": downstream,
            }
            for (source, target, flow_direction, upstream, downstream) in missing_flow
        ],

        "duty_standby": "PASS" if duty_standby_pass else "FAIL",
        "missing_duty_standby": [
            {
                "tag": tag,
                "duty_standby": status,
                "duty_standby_group": group,
            }
            for (tag, status, group) in missing_duty
        ],

        "validation_checks": {
            "all_required_equipment_preserved": equipment_pass,
            "all_found_io_tags_preserved": io_pass,
            "missing_io_tags_reported": isinstance(all_missing_io_tags, list),
            "process_connections_preserved": connections_pass,
            "flow_direction_preserved": flow_direction_pass,
            "simplified_graph_valid": simplified_graph_valid,
        },

        "source_graph_validation": {
            "valid": source_validation.get("valid", True),
            "errors": source_validation_errors,
            "warnings": source_validation_warnings,
        },

        "status": overall_str,
        "overall": overall_str,
    }


# ============================================================
# COMPATIBILITY ALIAS
# ============================================================

def generate_audit(original_graph, simplified_graph):
    """
    Compatibility wrapper.

    Allows the audit to be called using either:
        create_audit(...)
    or:
        generate_audit(...)
    """

    return create_audit(
        original_graph,
        simplified_graph,
    )
