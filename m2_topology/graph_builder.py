"""
UNTANGLE - Topology Graph Builder

Harshada responsibility:
P&ID symbols + process lines + associations + IO list
                    ↓
              graph_full.json

Requirements:
- NetworkX directed graph
- Preserve equipment and IO information
- Build only validated process and instrument associations
- Keep unresolved process lines for validation
- Support junction and pump-pattern information
"""

from collections import deque
import json
from pathlib import Path

import networkx as nx

from m2_topology.junction_detection import detect_junctions
from m2_topology.flow_direction import determine_flow_direction
from m2_topology.pump_patterns import detect_pump_patterns


INSTRUMENT_NODE_TYPES = {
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


# ============================================================
# LOAD JSON
# ============================================================

def load_json(path):
    with open(path, "r", encoding="utf-8") as file:
        return json.load(file)


def _normalize_tag(tag):
    if not tag:
        return None
    cleaned = str(tag).strip().upper()
    return cleaned or None


def _is_instrument_node(node):
    node_type = str(
        node.get("class_name")
        or node.get("type")
        or ""
    ).strip().lower()
    if any(inst in node_type for inst in INSTRUMENT_NODE_TYPES):
        return True
    return False


# ============================================================
# IO INDEX
# ============================================================

def build_io_index(io_list):
    """
    Create:
        normalized_tag -> IO information
    """
    io_index = {}

    for item in io_list:
        tag = _normalize_tag(item.get("tag"))

        if not tag:
            continue

        if tag not in io_index:
            io_index[tag] = {
                "io_type": item.get("type"),
                "description": item.get("description"),
                "loop": item.get("loop"),
                "expected_status": item.get("expected_status"),
            }

    return io_index


# ============================================================
# NODE BUILDING
# ============================================================

def build_nodes(symbols, io_list):
    """
    Convert M1 symbols into graph nodes.

    Every detected symbol becomes a node.
    IO information is attached when its tag exists
    in the IO list.
    """

    io_index = build_io_index(io_list)

    nodes = []

    for symbol in symbols:
        symbol_id = symbol.get("id")

        if not symbol_id:
            continue

        raw_tag = symbol.get("tag")
        norm_tag = _normalize_tag(raw_tag)
        class_name = symbol.get("class_name") or symbol.get("type")

        node = {
            "id": symbol_id,
            "tag": raw_tag,
            "type": class_name,
            "class_name": class_name,
            "page": symbol.get("page"),
            "bbox": symbol.get("bbox"),
            "confidence": symbol.get("confidence"),
            "is_io": False,
            "preserve": True,
        }

        # ----------------------------------------------------
        # Attach IO information
        # ----------------------------------------------------

        if norm_tag and norm_tag in io_index:
            io_data = io_index[norm_tag]

            node["is_io"] = True
            node["io_type"] = io_data.get("io_type")
            node["description"] = io_data.get("description")
            node["loop"] = io_data.get("loop")
            node["expected_status"] = io_data.get("expected_status")

        nodes.append(node)

    return nodes


# ============================================================
# PROCESS CONNECTION EXTRACTION
# ============================================================

def build_process_connections(lines, associations):
    """
    Build process-line connection information from
    connects_from / connects_to associations.

    Instrument lines are intentionally excluded.
    """

    process_line_ids = {
        line.get("id")
        for line in lines
        if line.get("line_type") == "process"
    }

    connections = {}

    for association in associations:
        line_id = association.get("source_id")

        if line_id not in process_line_ids:
            continue

        relation = association.get("relation")
        symbol_id = association.get("target_id")

        if relation not in {"connects_from", "connects_to"}:
            continue

        if not symbol_id:
            continue

        connections.setdefault(
            line_id,
            {
                "source": None,
                "target": None,
            },
        )

        if relation == "connects_from":
            connections[line_id]["source"] = symbol_id

        elif relation == "connects_to":
            connections[line_id]["target"] = symbol_id

    return connections


# ============================================================
# EDGE BUILDING
# ============================================================

def _build_line_graph_helpers(lines, associations):
    """Build adjacency indices for symbol-to-line and line-to-line associations."""
    line_by_id = {
        line.get("id"): line
        for line in lines
        if line.get("id")
    }
    line_endpoints: dict[str, dict[str, str | None]] = {}
    line_links: dict[str, set[str]] = {}

    for assoc in associations:
        src = assoc.get("source_id")
        tgt = assoc.get("target_id")
        rel = assoc.get("relation")
        if not src or not tgt:
            continue

        if rel in {"connects_from", "connects_to"}:
            entry = line_endpoints.setdefault(src, {"from": None, "to": None})
            if rel == "connects_from":
                entry["from"] = tgt
            else:
                entry["to"] = tgt
        elif rel in {"connects_line", "taps_line"}:
            line_links.setdefault(src, set()).add(tgt)
            line_links.setdefault(tgt, set()).add(src)

    return line_by_id, line_endpoints, line_links


def build_edges(lines, associations, node_ids):
    """
    Create process edges only when both endpoints are known.

    Supports:
    - Direct process lines with both connects_from and connects_to endpoints.
    - Multi-segment orthogonal process lines linked via connects_line / taps_line
      when tracing from one known symbol reaches a distinct symbol.

    IMPORTANT:
    A process line with only one reachable endpoint is NOT connected
    artificially. It is reported as unresolved.
    """

    process_connections = build_process_connections(
        lines,
        associations,
    )

    line_by_id, line_endpoints, line_links = _build_line_graph_helpers(
        lines,
        associations,
    )

    edges = []
    unresolved_lines = []
    seen_pairs = set()

    for line in lines:

        if line.get("line_type") != "process":
            continue

        line_id = line.get("id")

        connection = process_connections.get(
            line_id,
            {
                "source": None,
                "target": None,
            },
        )

        source = connection.get("source")
        target = connection.get("target")

        # Attempt multi-segment orthogonal pipe tracing if one endpoint is open
        # and linked to another non-instrument segment.
        if (bool(source) ^ bool(target)) and line_id in line_links:
            known_sym = source or target
            visited = {line_id}
            queue = deque(line_links.get(line_id, set()))
            reached_sym = None

            while queue and reached_sym is None:
                cur_lid = queue.popleft()
                if cur_lid in visited:
                    continue
                visited.add(cur_lid)

                cur_line = line_by_id.get(cur_lid)
                if cur_line and cur_line.get("line_type") == "instrument":
                    continue

                ep = line_endpoints.get(cur_lid, {})
                for candidate_sym in (ep.get("from"), ep.get("to")):
                    if (
                        candidate_sym
                        and candidate_sym in node_ids
                        and candidate_sym != known_sym
                    ):
                        reached_sym = candidate_sym
                        break

                if reached_sym is None:
                    for nxt in line_links.get(cur_lid, set()):
                        if nxt not in visited:
                            queue.append(nxt)

            if reached_sym:
                if source and not target:
                    target = reached_sym
                elif target and not source:
                    source = reached_sym

        # ----------------------------------------------------
        # Unresolved process line
        # ----------------------------------------------------

        if not source or not target:
            unresolved_lines.append(line_id)
            continue

        # ----------------------------------------------------
        # Invalid endpoint
        # ----------------------------------------------------

        if source not in node_ids or target not in node_ids or source == target:
            unresolved_lines.append(line_id)
            continue

        if (source, target) in seen_pairs:
            continue
        seen_pairs.add((source, target))

        edges.append(
            {
                "id": f"EDGE-{len(edges) + 1:03d}",
                "source": source,
                "target": target,
                "line_id": line_id,
                "line_type": "process",
                "page": line.get("page"),
                "confidence": line.get("confidence"),
                "validated": False,
            }
        )

    return edges, unresolved_lines


def build_instrument_edges(lines, associations, nodes, existing_pairs):
    """
    Build validated instrument signal edges strictly from M1 associations:
    1. A line connecting an equipment node directly to an instrument node.
    2. An instrument line connecting an instrument node to a process/equipment line
       via taps_line or connects_line.
    """
    node_map = {n["id"]: n for n in nodes if n.get("id")}
    line_by_id, line_endpoints, line_links = _build_line_graph_helpers(
        lines,
        associations,
    )

    inst_edges = []
    seen = set(existing_pairs)

    for line in lines:
        line_id = line.get("id")
        if not line_id:
            continue

        ep = line_endpoints.get(line_id, {})
        sym_a = ep.get("from")
        sym_b = ep.get("to")

        node_a = node_map.get(sym_a) if sym_a else None
        node_b = node_map.get(sym_b) if sym_b else None

        # Case 1: Direct connection between equipment and instrument
        if node_a and node_b and sym_a != sym_b:
            a_is_inst = _is_instrument_node(node_a)
            b_is_inst = _is_instrument_node(node_b)
            if a_is_inst != b_is_inst:
                equip_id = sym_b if a_is_inst else sym_a
                inst_id = sym_a if a_is_inst else sym_b
                if (equip_id, inst_id) not in seen:
                    seen.add((equip_id, inst_id))
                    inst_edges.append({
                        "id": f"SIG-{len(inst_edges) + 1:03d}",
                        "source": equip_id,
                        "target": inst_id,
                        "line_id": line_id,
                        "line_type": "instrument",
                        "relation": "instrument_signal",
                        "page": line.get("page"),
                        "confidence": line.get("confidence"),
                        "validated": True,
                    })
                continue

        # Case 2: Instrument line tapping onto a process/equipment line
        if line.get("line_type") == "instrument":
            inst_sym = None
            if node_a and _is_instrument_node(node_a):
                inst_sym = sym_a
            elif node_b and _is_instrument_node(node_b):
                inst_sym = sym_b

            if not inst_sym:
                continue

            visited = {line_id}
            queue = deque(line_links.get(line_id, set()))
            target_equip = None

            while queue and target_equip is None:
                cur_lid = queue.popleft()
                if cur_lid in visited:
                    continue
                visited.add(cur_lid)

                cur_ep = line_endpoints.get(cur_lid, {})
                for cand in (cur_ep.get("from"), cur_ep.get("to")):
                    cand_node = node_map.get(cand) if cand else None
                    if cand_node and not _is_instrument_node(cand_node):
                        target_equip = cand
                        break

                if target_equip is None:
                    for nxt in line_links.get(cur_lid, set()):
                        if nxt not in visited:
                            queue.append(nxt)

            if target_equip and (target_equip, inst_sym) not in seen:
                seen.add((target_equip, inst_sym))
                inst_edges.append({
                    "id": f"SIG-{len(inst_edges) + 1:03d}",
                    "source": target_equip,
                    "target": inst_sym,
                    "line_id": line_id,
                    "line_type": "instrument",
                    "relation": "instrument_tap",
                    "page": line.get("page"),
                    "confidence": line.get("confidence"),
                    "validated": True,
                })

    return inst_edges


# ============================================================
# NETWORKX GRAPH
# ============================================================

def create_networkx_graph(nodes, edges):
    """
    Create the directed process graph using NetworkX.
    """

    graph = nx.DiGraph()

    for node in nodes:
        graph.add_node(
            node["id"],
            **node,
        )

    for edge in edges:
        graph.add_edge(
            edge["source"],
            edge["target"],
            **edge,
        )

    return graph


# ============================================================
# EDGE VALIDATION
# ============================================================

def validate_edges(edges, node_ids):
    """
    Basic endpoint validation.

    Detailed topology validation is handled separately by
    topology_validator.py.
    """

    for edge in edges:
        source_exists = edge.get("source") in node_ids
        target_exists = edge.get("target") in node_ids

        edge["validated"] = (
            source_exists
            and target_exists
        )

    return edges


# ============================================================
# IO VALIDATION
# ============================================================

def validate_io(nodes, io_list):
    """
    Compare expected IO tags with detected graph nodes.
    """

    raw_expected = [
        _normalize_tag(item.get("tag"))
        for item in io_list
        if _normalize_tag(item.get("tag"))
    ]

    tag_counts: dict[str, int] = {}
    for t in raw_expected:
        tag_counts[t] = tag_counts.get(t, 0) + 1
    duplicate_io_tags = sorted(t for t, c in tag_counts.items() if c > 1)

    expected_tags = set(raw_expected)

    detected_tags = {
        _normalize_tag(node.get("tag"))
        for node in nodes
        if _normalize_tag(node.get("tag"))
    }

    found_tags = expected_tags & detected_tags
    missing_tags = expected_tags - detected_tags
    extra_tags = detected_tags - expected_tags

    return {
        "expected_tags": sorted(expected_tags),
        "expected_count": len(expected_tags),
        "found_count": len(found_tags),
        "missing_count": len(missing_tags),
        "missing_tags": sorted(missing_tags),
        "extra_tags": sorted(extra_tags),
        "duplicate_io_tags": duplicate_io_tags,
    }


# ============================================================
# MAIN GRAPH BUILDER
# ============================================================

def build_graph(
    symbols,
    lines,
    associations,
    io_list,
):
    """
    Complete Phase 3 Step 1 graph construction.

    Input:
        symbols
        lines
        associations
        io_list

    Output:
        graph_full-compatible dictionary
    """

    # --------------------------------------------------------
    # 1. Nodes
    # --------------------------------------------------------

    nodes = build_nodes(
        symbols,
        io_list,
    )

    node_ids = {
        node["id"]
        for node in nodes
    }

    # --------------------------------------------------------
    # 2. Process edges & instrument signal edges
    # --------------------------------------------------------

    process_edges, unresolved_process_lines = build_edges(
        lines,
        associations,
        node_ids,
    )

    existing_pairs = {
        (e["source"], e["target"])
        for e in process_edges
    }

    instrument_edges = build_instrument_edges(
        lines,
        associations,
        nodes,
        existing_pairs,
    )

    edges = process_edges + instrument_edges

    # Record candidates that were not classified as process/instrument lines
    # (excluding mixed equipment-to-instrument lines already captured as signal edges).
    captured_line_ids = {e.get("line_id") for e in edges if e.get("line_id")}
    unclassified_lines = [
        line.get("id")
        for line in lines
        if line.get("id")
        and line.get("line_type") not in {"process", "instrument"}
        and line.get("id") not in captured_line_ids
    ]

    # --------------------------------------------------------
    # 3. Basic edge validation
    # --------------------------------------------------------

    edges = validate_edges(
        edges,
        node_ids,
    )

    # --------------------------------------------------------
    # 4. NetworkX directed graph
    # --------------------------------------------------------

    nx_graph = create_networkx_graph(
        nodes,
        edges,
    )

    # --------------------------------------------------------
    # 5. Flow direction
    # --------------------------------------------------------

    flow_graph = {
        "nodes": nodes,
        "edges": edges,
    }

    flow_graph = determine_flow_direction(
        flow_graph,
        lines=lines,
    )

    nodes = flow_graph["nodes"]
    edges = flow_graph["edges"]

    # Ensure instrument signal edges remain consistent with source -> target
    # and multi-segment geometry-inferred process edges align source/target with flow.
    for edge in edges:
        if edge.get("line_type") == "instrument":
            edge["upstream"] = edge.get("source")
            edge["downstream"] = edge.get("target")
            edge["flow_direction"] = "forward"
        elif (
            edge.get("direction_source") in {"line_geometry", "node_geometry"}
            and edge.get("upstream")
            and edge.get("downstream")
            and edge["upstream"] != edge.get("source")
        ):
            edge["source"] = edge["upstream"]
            edge["target"] = edge["downstream"]
            edge["flow_direction"] = "forward"

    # --------------------------------------------------------
    # 6. Junction detection
    # --------------------------------------------------------

    junctions = detect_junctions(lines)

    # --------------------------------------------------------
    # 7. Pump patterns
    # --------------------------------------------------------

    pattern_graph = {
        "nodes": nodes,
        "edges": edges,
    }

    pump_patterns = detect_pump_patterns(pattern_graph)

    # --------------------------------------------------------
    # 8. IO validation
    # --------------------------------------------------------

    io_validation = validate_io(
        nodes,
        io_list,
    )

    # --------------------------------------------------------
    # 9. Final graph object
    # --------------------------------------------------------

    graph = {
        "nodes": nodes,
        "edges": edges,
        "junctions": junctions,
        "pump_patterns": pump_patterns,

        "metadata": {
            "node_count": len(nodes),
            "edge_count": len(edges),
            "process_edge_count": len(process_edges),
            "instrument_edge_count": len(instrument_edges),

            "networkx_node_count": nx_graph.number_of_nodes(),
            "networkx_edge_count": nx_graph.number_of_edges(),

            "source": "M1",
            "graph_type": "directed",

            "io_expected_tags": io_validation["expected_tags"],
            "io_expected_count": io_validation["expected_count"],
            "io_found_count": io_validation["found_count"],
            "io_missing_count": io_validation["missing_count"],
            "io_missing_tags": io_validation["missing_tags"],
            "io_extra_tags": io_validation["extra_tags"],
            "io_duplicate_tags": io_validation["duplicate_io_tags"],

            "unresolved_process_lines": unresolved_process_lines,
            "unclassified_lines": unclassified_lines,
        },
    }

    return graph


# ============================================================
# BUILD FROM FILES
# ============================================================

def build_graph_from_files(
    symbols_path,
    lines_path,
    associations_path,
    io_list_path,
    output_path=None,
):
    """
    Read M1 outputs and create graph_full.json.
    """

    symbols = load_json(symbols_path)
    lines = load_json(lines_path)
    associations = load_json(associations_path)
    io_list = load_json(io_list_path)

    graph = build_graph(
        symbols=symbols,
        lines=lines,
        associations=associations,
        io_list=io_list,
    )

    if output_path:
        output_path = Path(output_path)

        output_path.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        with open(
            output_path,
            "w",
            encoding="utf-8",
        ) as file:
            json.dump(
                graph,
                file,
                indent=2,
            )

    return graph
