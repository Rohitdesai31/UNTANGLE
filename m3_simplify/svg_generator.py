"""
UNTANGLE - Phase 4
Step 5: SVG Generation

Generates the simplified process sketch.

Rules:
- Main process equipment is visible by default.
- Instrumentation remains preserved in graph_simple.json.
- Process connections are drawn using calculated orthogonal routes.
- Instrument signal connections are drawn orthogonally without overlapping.
- Flow direction is shown using arrows.
- Tags and equipment descriptions are shown.
- Interactive tags and symbols are grouped with IDs and metadata.
- Unresolved connections are clearly distinguished and never fabricated.
- SVG XML values are escaped safely.
"""

from __future__ import annotations
from typing import Any


# ============================================================
# XML SAFETY
# ============================================================

def escape_xml(value: Any) -> str:
    """Escape text before placing it inside SVG/XML."""
    val_str = str(value if value is not None else "")
    return (
        val_str
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
        .replace("'", "&apos;")
    )


# ============================================================
# NODE CLASSIFICATION
# ============================================================

INSTRUMENT_CLASSES = {
    "instrument",
    "transmitter",
    "sensor",
    "controller",
    "indicator",
    "analyzer",
    "switch",
    "flow_transmitter",
    "flow_indicator_controller",
    "flow_indicator",
    "pressure_transmitter",
    "pressure_indicator",
    "temperature_transmitter",
    "temperature_indicator",
    "level_transmitter",
    "level_indicator",
}

INSTRUMENT_PREFIXES = (
    "FT-", "TT-", "LT-", "PT-", "FIC-", "PIC-", "LIC-",
    "TI-", "PI-", "LI-", "AT-", "AIT-", "FC-", "PC-", "LC-", "TC-",
    "FIT-", "PIT-", "LIT-", "TIT-", "FE-", "TE-", "LE-", "PE-"
)


def get_node_class(node: dict) -> str:
    """Read the node class/type from the graph."""
    return (
        node.get("class_name")
        or node.get("type")
        or node.get("node_type")
        or ""
    ).lower().strip()


def is_instrument(node: dict) -> bool:
    """Return True when the node represents instrumentation."""
    class_name = get_node_class(node)
    if any(inst in class_name for inst in INSTRUMENT_CLASSES):
        return True
    tag = str(node.get("tag") or "").upper().strip()
    return tag.startswith(INSTRUMENT_PREFIXES)


def _split_tag_for_bubble(tag: str) -> tuple[str, str]:
    """Split tag e.g. 'FT-101' into ('FT', '101') for circular bubble rendering."""
    if not tag:
        return "", ""
    parts = tag.split("-", 1)
    if len(parts) == 2:
        return parts[0], parts[1]
    letters = ""
    digits = ""
    for ch in tag:
        if ch.isalpha():
            letters += ch
        elif ch.isdigit():
            digits += ch
    if letters and digits:
        return letters, digits
    return tag, ""


def _get_port_offsets(node: dict) -> tuple[int, int]:
    """Return (left_inlet_offset, right_outlet_offset) from node center."""
    node_type = get_node_class(node)
    if is_instrument(node):
        return 26, 26
    if "pump" in node_type or "compressor" in node_type or "motor" in node_type:
        return 32, 32
    if "tank" in node_type or "vessel" in node_type or "reactor" in node_type or "column" in node_type:
        return 42, 42
    if "valve" in node_type:
        return 25, 25
    if "heat_exchanger" in node_type or "cooler" in node_type or "heater" in node_type:
        return 35, 35
    if "outlet" in node_type or "inlet" in node_type:
        return 22, 22
    return 45, 45


def _get_vertical_port_offsets(node: dict) -> tuple[int, int]:
    """Return (top_offset, bottom_offset) from node center."""
    node_type = get_node_class(node)
    if is_instrument(node):
        return 26, 26
    if "pump" in node_type or "compressor" in node_type or "motor" in node_type:
        return 32, 32
    if "reactor" in node_type or "column" in node_type:
        return 50, 50
    if "tank" in node_type or "vessel" in node_type:
        return 44, 44
    if "valve" in node_type:
        return 28, 16
    if "heat_exchanger" in node_type or "cooler" in node_type or "heater" in node_type:
        return 35, 35
    if "outlet" in node_type or "inlet" in node_type:
        return 18, 18
    return 30, 30


def _clip_orthogonal_route(
    raw_route: list[list[float]],
    source: dict,
    target: dict,
) -> list[list[int]]:
    """
    Clip an orthogonal route cleanly to symbol boundary ports without
    turning orthogonal segments into diagonal segments.
    """
    s_layout = source.get("layout", {})
    t_layout = target.get("layout", {})
    x1 = int(s_layout.get("x", raw_route[0][0]))
    y1 = int(s_layout.get("y", raw_route[0][1]))
    x2 = int(t_layout.get("x", raw_route[-1][0]))
    y2 = int(t_layout.get("y", raw_route[-1][1]))

    s_left, s_right = _get_port_offsets(source)
    t_left, t_right = _get_port_offsets(target)
    s_top, s_bot = _get_vertical_port_offsets(source)
    t_top, t_bot = _get_vertical_port_offsets(target)

    if len(raw_route) <= 2:
        if y1 == y2:
            if x2 >= x1:
                return [[x1 + s_right, y1], [x2 - t_left, y2]]
            return [[x1 - s_left, y1], [x2 + t_right, y2]]
        if x1 == x2:
            if y2 >= y1:
                return [[x1, y1 + s_bot], [x2, y2 - t_top]]
            return [[x1, y1 - s_top], [x2, y2 + t_bot]]
        if x2 >= x1:
            start_pt = [x1 + s_right, y1]
            end_pt = [x2 - t_left, y2]
        else:
            start_pt = [x1 - s_left, y1]
            end_pt = [x2 + t_right, y2]
        mid_x = (start_pt[0] + end_pt[0]) // 2
        return [start_pt, [mid_x, y1], [mid_x, y2], end_pt]

    p0 = [int(round(raw_route[0][0])), int(round(raw_route[0][1]))]
    p1 = [int(round(raw_route[1][0])), int(round(raw_route[1][1]))]
    pk_prev = [int(round(raw_route[-2][0])), int(round(raw_route[-2][1]))]
    pk = [int(round(raw_route[-1][0])), int(round(raw_route[-1][1]))]

    # First segment orientation
    if p1[1] == p0[1]:
        start_pt = [x1 + s_right, y1] if p1[0] >= p0[0] else [x1 - s_left, y1]
    else:
        start_pt = [x1, y1 + s_bot] if p1[1] >= p0[1] else [x1, y1 - s_top]

    # Last segment orientation
    if pk[1] == pk_prev[1]:
        end_pt = [x2 - t_left, y2] if pk[0] >= pk_prev[0] else [x2 + t_right, y2]
    else:
        end_pt = [x2, y2 - t_top] if pk[1] >= pk_prev[1] else [x2, y2 + t_bot]

    middle = [
        [int(round(pt[0])), int(round(pt[1]))]
        for pt in raw_route[1:-1]
    ]

    route = [start_pt] + middle + [end_pt]
    cleaned: list[list[int]] = []
    for pt in route:
        if not cleaned or pt != cleaned[-1]:
            cleaned.append(pt)
    return cleaned


def _build_flow_summary(nodes: list[dict], edges: list[dict], unresolved_count: int) -> str:
    node_map = {n.get("id"): n for n in nodes if n.get("id")}
    process_edges = [
        e for e in edges
        if e.get("line_type", "process") == "process"
        and e.get("source") in node_map
        and e.get("target") in node_map
    ]

    if process_edges:
        parts = []
        for e in process_edges:
            if e.get("flow_direction") == "reverse":
                src_id = e.get("downstream") or e.get("target")
                tgt_id = e.get("upstream") or e.get("source")
            else:
                src_id = e.get("upstream") or e.get("source")
                tgt_id = e.get("downstream") or e.get("target")
            src_tag = node_map[src_id].get("tag") or src_id
            tgt_tag = node_map[tgt_id].get("tag") or tgt_id
            parts.append(f"{src_tag} → {tgt_tag}")
        summary = " | ".join(parts)
        if unresolved_count > 0:
            summary += f" ({unresolved_count} unresolved process line{'s' if unresolved_count != 1 else ''})"
        return escape_xml(summary)

    equip_tags = [
        n.get("tag") or n.get("id")
        for n in nodes
        if not is_instrument(n) and (n.get("tag") or n.get("id"))
    ]
    base = "Equipment: " + ", ".join(equip_tags) if equip_tags else "Process Overview"
    if unresolved_count > 0:
        base += f" ({unresolved_count} unresolved process line{'s' if unresolved_count != 1 else ''})"
    return escape_xml(base)


# ============================================================
# SVG GENERATION
# ============================================================

def generate_svg(graph: dict, output_path: str) -> str:
    nodes = graph.get("nodes", [])
    edges = graph.get("edges", [])
    unresolved_lines = graph.get("metadata", {}).get("unresolved_process_lines", []) or []

    # --------------------------------------------------------
    # Determine canvas size from actual layout positions & routes
    # --------------------------------------------------------
    xs: list[float] = []
    ys: list[float] = []
    for node in nodes:
        layout = node.get("layout", {})
        if "x" in layout and "y" in layout:
            xs.append(float(layout["x"]))
            ys.append(float(layout["y"]))
    for edge in edges:
        for pt in edge.get("route", []):
            if isinstance(pt, (list, tuple)) and len(pt) >= 2:
                xs.append(float(pt[0]))
                ys.append(float(pt[1]))

    if xs and ys:
        width = max(1300, int(max(xs)) + 260)
        height = max(580, int(max(ys)) + 160)
    else:
        width = 1300
        height = 580

    node_map = {node["id"]: node for node in nodes if node.get("id")}
    flow_summary = _build_flow_summary(nodes, edges, len(unresolved_lines))

    # --------------------------------------------------------
    # SVG Header & Definitions
    # --------------------------------------------------------
    svg = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
        '<defs>',
        '  <marker id="arrow" markerWidth="8" markerHeight="8" refX="7" refY="3.5" orient="auto" markerUnits="strokeWidth">',
        '    <path d="M0,0.5 L7,3.5 L0,6.5 Z" fill="#263746"/>',
        '  </marker>',
        '  <marker id="arrow-cyan" markerWidth="8" markerHeight="8" refX="7" refY="3.5" orient="auto" markerUnits="strokeWidth">',
        '    <path d="M0,0.5 L7,3.5 L0,6.5 Z" fill="#06b6d4"/>',
        '  </marker>',
        '  <style>',
        '    .pipe { fill: none; stroke: #263746; stroke-width: 2.8; stroke-linecap: round; stroke-linejoin: round; }',
        '    .signal { fill: none; stroke: #2563eb; stroke-width: 2; stroke-dasharray: 6 4; stroke-linecap: round; stroke-linejoin: round; }',
        '    .unresolved-stub { fill: none; stroke: #f59e0b; stroke-width: 2; stroke-dasharray: 4 4; stroke-linecap: round; }',
        '    .equip-shape { fill: #ffffff; stroke: #263746; stroke-width: 2.5; stroke-linejoin: round; }',
        '    .instrument-shape { fill: #ffffff; stroke: #2563eb; stroke-width: 2; }',
        '    .tag-text { font-family: Inter, system-ui, -apple-system, sans-serif; font-size: 13px; font-weight: 700; fill: #0f172a; text-anchor: middle; paint-order: stroke fill; stroke: #ffffff; stroke-width: 5px; stroke-linejoin: round; }',
        '    .class-text { font-family: Inter, system-ui, -apple-system, sans-serif; font-size: 10px; font-weight: 600; fill: #475569; text-anchor: middle; text-transform: uppercase; letter-spacing: 0.5px; paint-order: stroke fill; stroke: #ffffff; stroke-width: 4px; stroke-linejoin: round; }',
        '    .pid-symbol-group { cursor: pointer; transition: transform 0.15s ease, filter 0.15s ease; }',
        '    .pid-symbol-group:hover .equip-shape { stroke: #06b6d4; stroke-width: 3.5; filter: drop-shadow(0 0 8px rgba(6, 182, 212, 0.7)); }',
        '    .pid-symbol-group:hover .instrument-shape { stroke: #06b6d4; stroke-width: 3; filter: drop-shadow(0 0 8px rgba(6, 182, 212, 0.7)); }',
        '    .pid-symbol-group.is-selected .equip-shape,',
        '    .pid-symbol-group.is-selected rect,',
        '    .pid-symbol-group.is-selected circle,',
        '    .pid-symbol-group.is-selected path {',
        '      stroke: #06b6d4 !important;',
        '      stroke-width: 3.5px !important;',
        '      filter: drop-shadow(0 0 10px rgba(6, 182, 212, 0.9)) !important;',
        '    }',
        '    .pid-symbol-group.is-selected .instrument-shape {',
        '      stroke: #06b6d4 !important;',
        '      stroke-width: 3.5px !important;',
        '      filter: drop-shadow(0 0 10px rgba(6, 182, 212, 0.9)) !important;',
        '    }',
        '  </style>',
        '</defs>',
        '',
        '<!-- Background canvas card -->',
        f'<rect width="{width}" height="{height}" fill="#f8fafc"/>',
        f'<rect x="25" y="25" width="{width - 50}" height="{height - 50}" rx="14" fill="#ffffff" stroke="#cbd5e1" stroke-width="1.5"/>',
        '',
        '<!-- Sketch Header -->',
        '<g class="sketch-header">',
        '  <text x="50" y="58" font-family="Inter, sans-serif" font-size="19" font-weight="700" fill="#0f172a">UNTANGLE — Simplified Process Sketch</text>',
        f'  <text x="50" y="80" font-family="Inter, sans-serif" font-size="12" font-weight="500" fill="#64748b">{flow_summary}</text>',
        '</g>',
        '',
        '<!-- Legend -->',
        f'<g class="sketch-legend" transform="translate({width - 340}, 45)">',
        '  <line x1="0" y1="10" x2="36" y2="10" class="pipe" marker-end="url(#arrow)"/>',
        '  <text x="44" y="14" font-family="Inter, sans-serif" font-size="11" font-weight="600" fill="#263746">Process Piping</text>',
        '  <line x1="150" y1="10" x2="186" y2="10" class="signal"/>',
        '  <text x="194" y="14" font-family="Inter, sans-serif" font-size="11" font-weight="600" fill="#2563eb">Signal Line</text>',
        '</g>',
        '',
    ]

    # ========================================================
    # 1. DRAW PROCESS CONNECTIONS & EXPLICIT INSTRUMENT EDGES
    # ========================================================
    svg.append('<!-- Process & Instrument Connections -->')
    instrument_edges_by_equip: dict[str, int] = {}

    for edge in edges:
        source_id = edge.get("source")
        target_id = edge.get("target")
        source = node_map.get(source_id)
        target = node_map.get(target_id)
        if not source or not target:
            continue

        s_layout = source.get("layout", {})
        t_layout = target.get("layout", {})
        if "x" not in s_layout or "y" not in s_layout or "x" not in t_layout or "y" not in t_layout:
            continue

        edge_id = escape_xml(edge.get("id") or f"EDGE-{source_id}-{target_id}")
        is_sig = edge.get("line_type") == "instrument"

        if is_sig:
            # Orthogonal dashed signal connection from equipment to instrument bubble
            if is_instrument(source) and not is_instrument(target):
                equip_node, inst_node = target, source
            else:
                equip_node, inst_node = source, target

            ex = int(equip_node["layout"]["x"])
            ey = int(equip_node["layout"]["y"])
            ix = int(inst_node["layout"]["x"])
            iy = int(inst_node["layout"]["y"])

            _, e_bot = _get_vertical_port_offsets(equip_node)
            e_top, _ = _get_vertical_port_offsets(equip_node)
            i_top, i_bot = _get_vertical_port_offsets(inst_node)

            stagger_idx = instrument_edges_by_equip.get(equip_node["id"], 0)
            instrument_edges_by_equip[equip_node["id"]] = stagger_idx + 1

            if iy >= ey:
                start_pt = [ex, ey + e_bot]
                end_pt = [ix, iy - i_top]
                if ex == ix:
                    sig_route = [start_pt, end_pt]
                else:
                    # Route clear of equipment labels (e.g. y + 66) using staggered corridor
                    corridor_y = min(end_pt[1] - 18, ey + max(e_bot + 26, 74) + stagger_idx * 14)
                    if corridor_y <= start_pt[1]:
                        corridor_y = (start_pt[1] + end_pt[1]) // 2
                    sig_route = [start_pt, [ex, corridor_y], [ix, corridor_y], end_pt]
            else:
                start_pt = [ex, ey - e_top]
                end_pt = [ix, iy + i_bot]
                if ex == ix:
                    sig_route = [start_pt, end_pt]
                else:
                    corridor_y = max(end_pt[1] + 18, ey - e_top - 22 - stagger_idx * 14)
                    sig_route = [start_pt, [ex, corridor_y], [ix, corridor_y], end_pt]

            points_str = " ".join(f"{pt[0]},{pt[1]}" for pt in sig_route)
            svg.append(
                f'<polyline id="{edge_id}" data-source="{escape_xml(source_id)}" '
                f'data-target="{escape_xml(target_id)}" points="{points_str}" class="signal"/>'
            )
            continue

        # Process pipe edge
        raw_route = edge.get("route", [])
        if len(raw_route) < 2:
            raw_route = [
                [s_layout["x"], s_layout["y"]],
                [t_layout["x"], t_layout["y"]],
            ]

        clipped_route = _clip_orthogonal_route(raw_route, source, target)
        if edge.get("flow_direction") == "reverse":
            clipped_route = list(reversed(clipped_route))

        points_str = " ".join(f"{pt[0]},{pt[1]}" for pt in clipped_route)
        svg.append(
            f'<polyline id="{edge_id}" data-source="{escape_xml(source_id)}" '
            f'data-target="{escape_xml(target_id)}" points="{points_str}" '
            f'class="pipe" marker-end="url(#arrow)"/>'
        )

    svg.append('')

    # ========================================================
    # 2. DRAW MAIN PROCESS EQUIPMENT
    # ========================================================
    svg.append('<!-- Process Equipment -->')
    for node in nodes:
        if is_instrument(node):
            continue

        layout = node.get("layout", {})
        if "x" not in layout or "y" not in layout:
            continue

        x = int(layout["x"])
        y = int(layout["y"])

        tag = escape_xml(node.get("tag") or node.get("id"))
        node_class = escape_xml(get_node_class(node) or "equipment")
        node_id = escape_xml(node.get("id") or tag)

        display_type = node_class.replace("_", " ").upper()

        svg.append(
            f'<g id="node-{node_id}" data-tag="{tag}" data-node-id="{node_id}" data-node-type="{node_class}" '
            f'class="pid-symbol-group pid-equipment-group" cursor="pointer">'
        )

        if "pump" in node_class or "compressor" in node_class or "motor" in node_class:
            svg.append(f'  <circle cx="{x}" cy="{y}" r="32" class="equip-shape"/>')
            svg.append(
                f'  <path d="M {x - 14} {y - 18} L {x + 18} {y} L {x - 14} {y + 18} Z" '
                f'fill="#f1f5f9" stroke="#263746" stroke-width="2"/>'
            )
            svg.append(f'  <text x="{x}" y="{y + 50}" class="tag-text">{tag}</text>')
            svg.append(f'  <text x="{x}" y="{y + 64}" class="class-text">{display_type}</text>')

        elif "tank" in node_class or "vessel" in node_class:
            svg.append(
                f'  <path d="M {x - 40} {y - 28} Q {x - 40} {y - 44} {x} {y - 44} Q {x + 40} {y - 44} {x + 40} {y - 28} '
                f'V {y + 28} Q {x + 40} {y + 44} {x} {y + 44} Q {x - 40} {y + 44} {x - 40} {y + 28} Z" class="equip-shape"/>'
            )
            svg.append(f'  <line x1="{x - 40}" y1="{y - 20}" x2="{x + 40}" y2="{y - 20}" stroke="#cbd5e1" stroke-width="1.5"/>')
            svg.append(f'  <text x="{x}" y="{y + 2}" class="tag-text">{tag}</text>')
            svg.append(f'  <text x="{x}" y="{y + 18}" class="class-text">{display_type}</text>')

        elif "reactor" in node_class or "column" in node_class:
            svg.append(
                f'  <path d="M {x - 42} {y - 34} Q {x - 42} {y - 50} {x} {y - 50} Q {x + 42} {y - 50} {x + 42} {y - 34} '
                f'V {y + 34} Q {x + 42} {y + 50} {x} {y + 50} Q {x - 42} {y + 50} {x - 42} {y + 34} Z" class="equip-shape"/>'
            )
            svg.append(f'  <line x1="{x - 42}" y1="{y - 22}" x2="{x + 42}" y2="{y - 22}" stroke="#cbd5e1" stroke-width="1.5"/>')
            svg.append(f'  <line x1="{x - 30}" y1="{y + 18}" x2="{x + 30}" y2="{y + 18}" stroke="#94a3b8" stroke-width="2" stroke-dasharray="4 3"/>')
            svg.append(f'  <text x="{x}" y="{y}" class="tag-text">{tag}</text>')
            svg.append(f'  <text x="{x}" y="{y + 15}" class="class-text">{display_type}</text>')

        elif "valve" in node_class:
            svg.append(
                f'  <path d="M {x - 25} {y - 15} L {x + 25} {y + 15} L {x + 25} {y - 15} L {x - 25} {y + 15} Z" class="equip-shape"/>'
            )
            svg.append(f'  <line x1="{x}" y1="{y}" x2="{x}" y2="{y - 24}" stroke="#263746" stroke-width="2.5"/>')
            svg.append(
                f'  <path d="M {x - 16} {y - 24} Q {x} {y - 32} {x + 16} {y - 24} Z" '
                f'fill="#f1f5f9" stroke="#263746" stroke-width="2"/>'
            )
            svg.append(f'  <text x="{x}" y="{y + 34}" class="tag-text">{tag}</text>')
            svg.append(f'  <text x="{x}" y="{y + 48}" class="class-text">{display_type}</text>')

        elif "heat_exchanger" in node_class or "cooler" in node_class or "heater" in node_class:
            svg.append(f'  <circle cx="{x}" cy="{y}" r="35" class="equip-shape"/>')
            svg.append(
                f'  <path d="M {x - 24} {y} C {x - 10} {y - 18}, {x + 10} {y + 18}, {x + 24} {y}" '
                f'fill="none" stroke="#263746" stroke-width="2"/>'
            )
            svg.append(f'  <text x="{x}" y="{y + 52}" class="tag-text">{tag}</text>')
            svg.append(f'  <text x="{x}" y="{y + 66}" class="class-text">{display_type}</text>')

        elif "outlet" in node_class or "inlet" in node_class:
            svg.append(
                f'  <path d="M {x - 22} {y - 18} H {x + 8} L {x + 22} {y} L {x + 8} {y + 18} H {x - 22} Z" class="equip-shape"/>'
            )
            svg.append(f'  <text x="{x}" y="{y + 4}" class="tag-text">{tag}</text>')

        else:
            svg.append(f'  <rect x="{x - 45}" y="{y - 30}" width="90" height="60" rx="8" class="equip-shape"/>')
            svg.append(f'  <text x="{x}" y="{y - 2}" class="tag-text">{tag}</text>')
            svg.append(f'  <text x="{x}" y="{y + 15}" class="class-text">{display_type}</text>')

        svg.append('</g>')

    svg.append('')

    # ========================================================
    # 3. DRAW INSTRUMENTATION
    # ========================================================
    svg.append('<!-- Instrumentation -->')
    for node in nodes:
        if not is_instrument(node):
            continue

        layout = node.get("layout", {})
        if "x" not in layout or "y" not in layout:
            continue

        x = int(layout["x"])
        y = int(layout["y"])

        tag = escape_xml(node.get("tag") or node.get("id"))
        node_class = escape_xml(get_node_class(node) or "instrument")
        node_id = escape_xml(node.get("id") or tag)

        type_code, loop_num = _split_tag_for_bubble(node.get("tag") or "")
        type_code = escape_xml(type_code or "INST")
        loop_num = escape_xml(loop_num or "")

        svg.append(
            f'<g id="node-{node_id}" data-tag="{tag}" data-node-id="{node_id}" data-node-type="{node_class}" '
            f'class="pid-symbol-group pid-instrument-group" cursor="pointer">'
        )
        svg.append(f'  <circle cx="{x}" cy="{y}" r="26" class="instrument-shape"/>')
        svg.append(f'  <line x1="{x - 26}" y1="{y}" x2="{x + 26}" y2="{y}" stroke="#93c5fd" stroke-width="1.2"/>')
        svg.append(f'  <text x="{x}" y="{y - 5}" class="tag-text" font-size="11">{type_code}</text>')
        svg.append(f'  <text x="{x}" y="{y + 14}" class="class-text" font-size="10" fill="#2563eb">{loop_num}</text>')
        svg.append(f'  <text x="{x}" y="{y + 40}" class="tag-text" font-size="11">{tag}</text>')
        svg.append('</g>')

    # --------------------------------------------------------
    # Close SVG
    # --------------------------------------------------------
    svg.append('</svg>')

    with open(output_path, "w", encoding="utf-8") as file:
        file.write("\n".join(svg))

    return output_path


# ============================================================
# MAPPING
# ============================================================

def create_mapping(graph: dict) -> dict:
    """
    Create mapping between simplified sketch elements
    and their original graph elements.
    """
    mapping = {
        "nodes": {},
        "edges": {},
    }

    for node in graph.get("nodes", []):
        tag = node.get("tag") or node.get("id")
        if not tag:
            continue
        mapping["nodes"][tag] = {
            "original_id": node.get("id"),
            "global_id": node.get("global_id"),
            "page": node.get("page"),
            "type": get_node_class(node),
            "visible_by_default": not is_instrument(node),
            "preserve": node.get("preserve", False),
        }

    for edge in graph.get("edges", []):
        edge_id = edge.get("id")
        if not edge_id:
            continue
        mapping["edges"][edge_id] = {
            "source": edge.get("source"),
            "target": edge.get("target"),
            "line_id": edge.get("line_id"),
            "line_type": edge.get("line_type"),
            "flow_direction": edge.get("flow_direction"),
            "route": edge.get("route", []),
        }

    return mapping
