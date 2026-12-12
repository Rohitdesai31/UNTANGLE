"""
UNTANGLE - Phase 4
Step 3: Process Sketch Layout

Rules:
- Main process flows left -> right.
- Parallel equipment is placed on separate rows.
- Instrumentation is placed below its related equipment.
- Existing process order from the P&ID is respected.
- Minimal crossings are supported by separating parallel paths.
- Layout information is added without changing topology.
"""


INSTRUMENT_CLASSES = {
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
}

INSTRUMENT_PREFIXES = (
    "FT-", "TT-", "LT-", "PT-", "FIC-", "PIC-", "LIC-",
    "TI-", "PI-", "LI-", "AT-", "AIT-", "FC-", "PC-", "LC-", "TC-",
    "FIT-", "PIT-", "LIT-", "TIT-", "FE-", "TE-", "LE-", "PE-"
)


def is_instrument(node):
    class_name = str(node.get("class_name") or node.get("type") or "").lower().strip()
    if class_name in INSTRUMENT_CLASSES:
        return True
    tag = str(node.get("tag") or "").upper().strip()
    return tag.startswith(INSTRUMENT_PREFIXES)


def is_process_equipment(node):
    return not is_instrument(node)


def get_node_x(node):
    """
    Get the original x-position of a node.
    Used only to preserve the original process ordering.
    """
    if node.get("x") is not None:
        return node["x"]

    bbox = node.get("bbox", [])
    if bbox:
        return bbox[0]

    return 0


def is_process_edge(edge):
    """
    Determine whether an edge represents a process connection.
    If the edge explicitly specifies a line type, use it.
    Otherwise treat the graph edge as a process connection.
    """
    line_type = edge.get("line_type")
    if line_type:
        return line_type == "process"
    return True


def get_parallel_groups(graph):
    """
    Get parallel/duty-standby equipment groups.
    """
    groups = []
    for pattern in graph.get("pump_patterns", []):
        pump_ids = pattern.get("pump_ids", [])
        if len(pump_ids) >= 2:
            groups.append(set(pump_ids))
    return groups


def calculate_layout(graph):
    nodes = graph.get("nodes", [])
    edges = graph.get("edges", [])

    # --------------------------------------------------
    # 1. Create node lookup
    # --------------------------------------------------
    node_map = {
        node["id"]: node
        for node in nodes
    }

    # --------------------------------------------------
    # 2. Find nodes participating in process connections
    # --------------------------------------------------
    process_ids = set()
    for edge in edges:
        if not is_process_edge(edge):
            continue
        source = edge.get("source")
        target = edge.get("target")
        if source in node_map:
            process_ids.add(source)
        if target in node_map:
            process_ids.add(target)

    # --------------------------------------------------
    # 3. Main process nodes
    # --------------------------------------------------
    # Any node participating in process edges, plus any detected process equipment
    process_nodes = [
        node
        for node in nodes
        if node["id"] in process_ids or is_process_equipment(node)
    ]

    # Preserve original P&ID left-to-right order.
    process_nodes.sort(key=get_node_x)

    start_x = 180
    process_y = 240
    parallel_offset = 130
    horizontal_gap = 300

    # --------------------------------------------------
    # 4. Detect parallel equipment
    # --------------------------------------------------
    parallel_groups = get_parallel_groups(graph)
    parallel_node_ids = set()
    for group in parallel_groups:
        parallel_node_ids.update(group)

    # --------------------------------------------------
    # 5. Create logical process stages
    # Parallel equipment occupies ONE process stage.
    # --------------------------------------------------
    stages = []
    assigned = set()

    for node in process_nodes:
        node_id = node["id"]
        if node_id in assigned:
            continue

        matching_group = None
        for group in parallel_groups:
            if node_id in group:
                matching_group = group
                break

        if matching_group:
            group_nodes = [
                n
                for n in process_nodes
                if n["id"] in matching_group
            ]
            group_nodes.sort(key=get_node_x)
            stages.append(group_nodes)
            for group_node in group_nodes:
                assigned.add(group_node["id"])
        else:
            stages.append([node])
            assigned.add(node_id)

    # --------------------------------------------------
    # 6. Assign process layout
    # --------------------------------------------------
    for stage_index, stage in enumerate(stages):
        stage_x = start_x + stage_index * horizontal_gap

        if len(stage) == 1:
            node = stage[0]
            node["layout"] = {
                "x": stage_x,
                "y": process_y,
                "row": "process",
            }
        else:
            middle = (len(stage) - 1) / 2
            for index, node in enumerate(stage):
                y = process_y + ((index - middle) * parallel_offset)
                node["layout"] = {
                    "x": stage_x,
                    "y": int(y),
                    "row": "parallel",
                }

    # --------------------------------------------------
    # 7. Find instruments / non-process nodes
    # --------------------------------------------------
    process_node_ids = {node["id"] for node in process_nodes}
    instrument_nodes = [
        node
        for node in nodes
        if node["id"] not in process_node_ids
    ]
    instrument_nodes.sort(key=get_node_x)

    # --------------------------------------------------
    # 8. Place instruments below related equipment
    # --------------------------------------------------
    instrument_y = 430

    # Group instruments by their related process node
    equipment_instrument_map = {}

    for node in instrument_nodes:
        related_process_node = None

        # Try to find an explicit instrument edge connection
        for edge in edges:
            source = edge.get("source")
            target = edge.get("target")

            if source == node["id"] and target in process_node_ids:
                related_process_node = node_map.get(target)
                break
            if target == node["id"] and source in process_node_ids:
                related_process_node = node_map.get(source)
                break

        # Try to match by IO loop
        if not related_process_node and node.get("loop"):
            node_loop = str(node.get("loop")).strip().lower()
            for p_node in process_nodes:
                if str(p_node.get("loop", "")).strip().lower() == node_loop:
                    related_process_node = p_node
                    break

        # Fallback: nearest process node by original X coordinate
        if not related_process_node and process_nodes:
            inst_orig_x = get_node_x(node)
            related_process_node = min(
                process_nodes,
                key=lambda p: abs(get_node_x(p) - inst_orig_x)
            )

        eq_id = related_process_node["id"] if related_process_node else "__none__"
        equipment_instrument_map.setdefault(eq_id, []).append(node)

    # Expand horizontal stage spacing if an equipment item carries many instruments.
    max_inst_group = max(
        (len(v) for k, v in equipment_instrument_map.items() if k != "__none__"),
        default=1,
    )
    if max_inst_group > 3:
        new_gap = max(horizontal_gap, max_inst_group * 105 + 60)
        for stage_index, stage in enumerate(stages):
            new_x = start_x + stage_index * new_gap
            for s_node in stage:
                s_node["layout"]["x"] = new_x
        horizontal_gap = new_gap

    # Distribute instruments neatly around their related equipment's X
    fallback_index = 0
    for eq_id, inst_list in equipment_instrument_map.items():
        if eq_id != "__none__" and eq_id in node_map:
            eq_node = node_map[eq_id]
            eq_x = eq_node["layout"]["x"]
            count = len(inst_list)
            offset_step = 95

            for i, inst_node in enumerate(inst_list):
                if count == 1:
                    inst_x = eq_x
                else:
                    shift = (i - (count - 1) / 2) * offset_step
                    inst_x = int(eq_x + shift)

                inst_node["layout"] = {
                    "x": inst_x,
                    "y": instrument_y,
                    "row": "instrument",
                    "related_equipment_id": eq_id,
                }
        else:
            for inst_node in inst_list:
                inst_x = start_x + fallback_index * horizontal_gap
                inst_node["layout"] = {
                    "x": inst_x,
                    "y": instrument_y,
                    "row": "instrument",
                    "related_equipment_id": None,
                }
                fallback_index += 1

    # --------------------------------------------------
    # 9. Store layout metadata
    # --------------------------------------------------
    graph["layout"] = {
        "direction": "left-to-right",
        "process_y": process_y,
        "instrument_y": instrument_y,
        "horizontal_gap": horizontal_gap,
        "parallel_offset": parallel_offset,
        "parallel_groups": [
            list(group)
            for group in parallel_groups
        ],
    }

    return graph
