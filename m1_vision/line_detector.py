from __future__ import annotations

import json
from pathlib import Path

import cv2
import numpy as np


def detect_lines(image_path: str, page: int = 1):
    """
    Detect line segments from a P&ID page image.

    Returns line candidates in page-image coordinates.
    """

    image = cv2.imread(image_path)

    if image is None:
        raise FileNotFoundError(
            f"Could not read image: {image_path}"
        )

    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)

    # Convert the drawing into a binary image.
    binary = cv2.adaptiveThreshold(
        gray,
        255,
        cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
        cv2.THRESH_BINARY_INV,
        31,
        10,
    )

    # Detect straight line segments.
    segments = cv2.HoughLinesP(
        binary,
        rho=1,
        theta=np.pi / 180,
        threshold=65,
        minLineLength=35,
        maxLineGap=15,
    )

    lines = []

    if segments is None:
        return lines

    for index, segment in enumerate(segments, start=1):
        x1, y1, x2, y2 = segment.reshape(-1)

        length = float(
            np.hypot(x2 - x1, y2 - y1)
        )

        if length < 35:
            continue

        lines.append({
            "id": f"LINE-{index:03d}",
            "points": [
                [int(x1), int(y1)],
                [int(x2), int(y2)],
            ],
            "line_type": "unknown",
            "confidence": 0.5,
            "page": page,
        })

    return lines


def _point_inside_box(point, bbox, pad=0):
    px, py = point
    x1, y1, x2, y2 = bbox
    return (x1 - pad) <= px <= (x2 + pad) and (y1 - pad) <= py <= (y2 + pad)


def filter_line_candidates(
    lines,
    image_width,
    image_height,
    symbols=None,
    ocr_data=None,
):
    """
    Remove obvious non-process-line candidates.

    Filtering is based on geometry (and optionally symbol/OCR containment),
    not on specific P&ID coordinates:
    - remove very short segments
    - remove segments far from horizontal/vertical orientation
    - remove segments lying on the page border
    - remove segments wholly enclosed inside an OCR text box or a single symbol bbox
    """

    filtered = []

    min_length = 45
    orientation_tolerance = 8
    border_margin_x = image_width * 0.02
    border_margin_y = image_height * 0.02

    for line in lines:
        (x1, y1), (x2, y2) = line["points"]

        dx = x2 - x1
        dy = y2 - y1

        length = float(np.hypot(dx, dy))

        # 1. Remove very short segments.
        if length < min_length:
            continue

        # 2. Calculate line angle.
        angle = abs(np.degrees(np.arctan2(dy, dx)))

        # Normalize angle to 0-90 degrees.
        if angle > 90:
            angle = 180 - angle

        # Keep approximately horizontal or vertical lines.
        horizontal = angle <= orientation_tolerance
        vertical = abs(angle - 90) <= orientation_tolerance

        if not (horizontal or vertical):
            continue

        # 3. Remove page-border lines.
        near_left = min(x1, x2) <= border_margin_x
        near_right = max(x1, x2) >= image_width - border_margin_x
        near_top = min(y1, y2) <= border_margin_y
        near_bottom = max(y1, y2) >= image_height - border_margin_y

        if near_left or near_right or near_top or near_bottom:
            continue

        # 4. Remove segments wholly inside a single symbol bounding box
        #    (these are symbol outline edges, not connecting lines).
        if symbols:
            enclosed_in_symbol = any(
                _point_inside_box((x1, y1), sym["bbox"], pad=6)
                and _point_inside_box((x2, y2), sym["bbox"], pad=6)
                for sym in symbols
                if isinstance(sym.get("bbox"), list) and len(sym["bbox"]) == 4
            )
            if enclosed_in_symbol:
                continue

        # 5. Remove segments wholly inside an OCR text box (text underlines/strokes).
        if ocr_data:
            enclosed_in_ocr = any(
                _point_inside_box((x1, y1), item["bbox"], pad=12)
                and _point_inside_box((x2, y2), item["bbox"], pad=12)
                for item in ocr_data
                if isinstance(item.get("bbox"), list) and len(item["bbox"]) == 4
            )
            if enclosed_in_ocr:
                continue

        filtered.append(line)

    return filtered


def merge_line_segments(lines, coordinate_tolerance=10, gap_tolerance=30):
    """
    Merge nearby collinear horizontal and vertical line segments.

    Segments are merged when:
    - they have the same orientation
    - they lie close to the same horizontal/vertical coordinate
    - the gap between them is small or they overlap
    """

    horizontal = []
    vertical = []

    for line in lines:
        (x1, y1), (x2, y2) = line["points"]

        if abs(y2 - y1) <= coordinate_tolerance:
            x_start = min(x1, x2)
            x_end = max(x1, x2)
            y = (y1 + y2) / 2

            horizontal.append({
                "x_start": x_start,
                "x_end": x_end,
                "y": y,
                "page": line["page"],
            })

        elif abs(x2 - x1) <= coordinate_tolerance:
            y_start = min(y1, y2)
            y_end = max(y1, y2)
            x = (x1 + x2) / 2

            vertical.append({
                "y_start": y_start,
                "y_end": y_end,
                "x": x,
                "page": line["page"],
            })

    def merge_horizontal_segments(segments):
        changed = True

        while changed:
            changed = False
            merged = []
            used = [False] * len(segments)

            for i, current in enumerate(segments):
                if used[i]:
                    continue

                x_start = current["x_start"]
                x_end = current["x_end"]
                y = current["y"]
                page = current["page"]

                for j in range(i + 1, len(segments)):
                    if used[j]:
                        continue

                    other = segments[j]

                    if abs(y - other["y"]) > coordinate_tolerance:
                        continue

                    gap = max(
                        other["x_start"] - x_end,
                        x_start - other["x_end"],
                        0,
                    )

                    if gap <= gap_tolerance:
                        x_start = min(x_start, other["x_start"])
                        x_end = max(x_end, other["x_end"])
                        y = (y + other["y"]) / 2
                        used[j] = True
                        changed = True

                used[i] = True

                merged.append({
                    "x_start": x_start,
                    "x_end": x_end,
                    "y": y,
                    "page": page,
                })

            segments = merged

        return segments

    def merge_vertical_segments(segments):
        changed = True

        while changed:
            changed = False
            merged = []
            used = [False] * len(segments)

            for i, current in enumerate(segments):
                if used[i]:
                    continue

                y_start = current["y_start"]
                y_end = current["y_end"]
                x = current["x"]
                page = current["page"]

                for j in range(i + 1, len(segments)):
                    if used[j]:
                        continue

                    other = segments[j]

                    if abs(x - other["x"]) > coordinate_tolerance:
                        continue

                    gap = max(
                        other["y_start"] - y_end,
                        y_start - other["y_end"],
                        0,
                    )

                    if gap <= gap_tolerance:
                        y_start = min(y_start, other["y_start"])
                        y_end = max(y_end, other["y_end"])
                        x = (x + other["x"]) / 2
                        used[j] = True
                        changed = True

                used[i] = True

                merged.append({
                    "y_start": y_start,
                    "y_end": y_end,
                    "x": x,
                    "page": page,
                })

            segments = merged

        return segments

    horizontal = merge_horizontal_segments(horizontal)
    vertical = merge_vertical_segments(vertical)

    merged_lines = []
    line_number = 1

    for segment in horizontal:
        merged_lines.append({
            "id": f"LINE-{line_number:03d}",
            "points": [
                [
                    int(segment["x_start"]),
                    int(segment["y"]),
                ],
                [
                    int(segment["x_end"]),
                    int(segment["y"]),
                ],
            ],
            "line_type": "unknown",
            "confidence": 0.5,
            "page": segment["page"],
        })
        line_number += 1

    for segment in vertical:
        merged_lines.append({
            "id": f"LINE-{line_number:03d}",
            "points": [
                [
                    int(segment["x"]),
                    int(segment["y_start"]),
                ],
                [
                    int(segment["x"]),
                    int(segment["y_end"]),
                ],
            ],
            "line_type": "unknown",
            "confidence": 0.5,
            "page": segment["page"],
        })
        line_number += 1

    return merged_lines


def _point_to_segment_distance(point, seg_a, seg_b):
    px, py = point
    x1, y1 = seg_a
    x2, y2 = seg_b

    dx = x2 - x1
    dy = y2 - y1
    seg_len_sq = dx * dx + dy * dy
    if seg_len_sq == 0:
        return float(np.hypot(px - x1, py - y1)), 0.0

    t = max(0.0, min(1.0, ((px - x1) * dx + (py - y1) * dy) / seg_len_sq))
    proj_x = x1 + t * dx
    proj_y = y1 + t * dy
    return float(np.hypot(px - proj_x, py - proj_y)), t


def associate_lines_with_lines(lines, max_distance=15):
    """
    Detect line-to-line T-junctions and shared-endpoint corners.

    Emits:
      - relation="taps_line" when an endpoint of source_id terminates on target_id's interior
      - relation="connects_line" when two lines meet at their endpoints (L-bend)
    """
    associations = []
    seen = set()

    for i, line_a in enumerate(lines):
        if len(line_a.get("points", [])) < 2:
            continue
        a1, a2 = line_a["points"][0], line_a["points"][-1]

        for j, line_b in enumerate(lines):
            if i == j or len(line_b.get("points", [])) < 2:
                continue
            b1, b2 = line_b["points"][0], line_b["points"][-1]

            for ep_a in (a1, a2):
                dist, t = _point_to_segment_distance(ep_a, b1, b2)
                if dist > max_distance:
                    continue

                conf = round(max(0.0, min(1.0, 1.0 / (1.0 + dist))), 3)

                if 0.05 < t < 0.95:
                    key = (line_a["id"], line_b["id"], "taps_line")
                    if key not in seen:
                        seen.add(key)
                        associations.append({
                            "source_id": line_a["id"],
                            "target_id": line_b["id"],
                            "relation": "taps_line",
                            "confidence": conf,
                        })
                else:
                    if i < j:
                        key = (line_a["id"], line_b["id"], "connects_line")
                        if key not in seen:
                            seen.add(key)
                            associations.append({
                                "source_id": line_a["id"],
                                "target_id": line_b["id"],
                                "relation": "connects_line",
                                "confidence": conf,
                            })

    return associations


def associate_lines_with_symbols(lines, symbols, max_distance=40):
    """
    Associate line endpoints with nearby detected symbols.

    A candidate association is accepted only when:
    1. The symbol is within max_distance.
    2. The endpoint approaches the symbol from a geometrically
       valid direction.

    A line is rejected if both endpoints map to the same symbol.
    """

    def point_to_bbox_distance(point, bbox):
        px, py = point
        x1, y1, x2, y2 = bbox

        dx = max(x1 - px, 0, px - x2)
        dy = max(y1 - py, 0, py - y2)

        return float(np.hypot(dx, dy))

    associations = []

    for line in lines:
        endpoint_a, endpoint_b = line["points"]

        endpoint_matches = []

        for endpoint_name, endpoint, other_endpoint in [
            ("endpoint_a", endpoint_a, endpoint_b),
            ("endpoint_b", endpoint_b, endpoint_a),
        ]:
            best_symbol = None
            best_distance = float("inf")

            for symbol in symbols:
                distance = point_to_bbox_distance(
                    endpoint,
                    symbol["bbox"],
                )

                if distance > max_distance:
                    continue

                if distance >= best_distance:
                    continue

                if not validate_endpoint_connection(
                    endpoint,
                    other_endpoint,
                    symbol["bbox"],
                    tolerance=max(18, min(max_distance, 25)),
                ):
                    continue

                best_symbol = symbol
                best_distance = distance

            if best_symbol is not None:
                endpoint_matches.append({
                    "endpoint": endpoint_name,
                    "symbol_id": best_symbol["id"],
                    "distance": round(best_distance, 2),
                })

        # Reject if both endpoints map to the same symbol.
        if len(endpoint_matches) == 2:
            if (
                endpoint_matches[0]["symbol_id"]
                == endpoint_matches[1]["symbol_id"]
            ):
                continue

        if endpoint_matches:
            for match in endpoint_matches:
                associations.append({
                    "source_id": line["id"],
                    "target_id": match["symbol_id"],
                    "relation": (
                        "connects_from"
                        if match["endpoint"] == "endpoint_a"
                        else "connects_to"
                    ),
                    "confidence": round(
                        max(
                            0.0,
                            min(
                                1.0,
                                1.0 / (1.0 + match["distance"]),
                            ),
                        ),
                        3,
                    ),
                })

    return associations


def classify_line_types(lines, associations, symbols):
    """
    Conservatively classify line candidates using detected symbol endpoints.

    A line is classified as:
    - instrument: all associated endpoint symbols are instrument-like
    - process: all associated endpoint symbols are equipment-like
    - unknown: no associations or mixed evidence

    This does not infer connectivity or create graph edges.
    """
    instrument_classes = {
        "instrument",
        "transmitter",
        "sensor",
        "controller",
        "indicator",
        "analyzer",
        "switch",
    }

    symbols_by_id = {
        str(symbol.get("id")): symbol
        for symbol in symbols
        if symbol.get("id") is not None
    }

    line_symbols = {}
    for association in associations:
        if association.get("relation") not in (None, "connects_from", "connects_to"):
            continue
        line_id = association.get("source_id")
        symbol_id = association.get("target_id")
        if line_id is None or symbol_id is None:
            continue
        line_symbols.setdefault(str(line_id), set()).add(str(symbol_id))

    for line in lines:
        linked_ids = line_symbols.get(str(line.get("id")), set())
        linked_symbols = [
            symbols_by_id[symbol_id]
            for symbol_id in linked_ids
            if symbol_id in symbols_by_id
        ]

        if not linked_symbols:
            line["line_type"] = "unknown"
            line["classification_reason"] = "no_symbol_endpoint_association"
            continue

        classes = set()
        for symbol in linked_symbols:
            raw_class = (
                symbol.get("class_name")
                or symbol.get("class")
                or symbol.get("type")
                or ""
            )
            classes.add(str(raw_class).strip().lower())

        instrument_flags = [
            any(name in symbol_class for name in instrument_classes)
            for symbol_class in classes
        ]

        if all(instrument_flags):
            line["line_type"] = "instrument"
            line["classification_reason"] = "instrument_symbol_associations"
        elif not any(instrument_flags):
            line["line_type"] = "process"
            line["classification_reason"] = "equipment_symbol_associations"
        else:
            line["line_type"] = "unknown"
            line["classification_reason"] = "mixed_symbol_associations"

    return lines


def validate_endpoint_connection(
    endpoint,
    other_endpoint,
    bbox,
    tolerance=15,
):
    """
    Validate whether a line endpoint represents a real connection
    to a symbol bounding box.

    Rules:
    1. The endpoint may be slightly inside the bbox, but must be
       close to one of its boundaries.
    2. The line must approach the symbol from that boundary's outside side.
    3. An endpoint deep inside the bbox is rejected.
    4. An endpoint outside the bbox is accepted only when it is
       close to a valid boundary and extends away from it.
    """

    px, py = endpoint
    ox, oy = other_endpoint

    x1, y1, x2, y2 = bbox

    dx = ox - px
    dy = oy - py

    horizontal = abs(dx) >= abs(dy)

    if horizontal:
        if not (y1 - tolerance <= py <= y2 + tolerance):
            return False

        # Endpoint is inside bbox horizontally
        if x1 <= px <= x2:
            distance_left = px - x1
            distance_right = x2 - px

            if distance_left <= tolerance and ox < px:
                return True

            if distance_right <= tolerance and ox > px:
                return True

            return False

        # Endpoint is LEFT of bbox (approaches from left -> other endpoint is further left)
        if px < x1:
            if x1 - px <= tolerance and ox < px:
                return True

        # Endpoint is RIGHT of bbox (approaches from right -> other endpoint is further right)
        if px > x2:
            if px - x2 <= tolerance and ox > px:
                return True

    else:
        if not (x1 - tolerance <= px <= x2 + tolerance):
            return False

        # Endpoint is inside bbox vertically
        if y1 <= py <= y2:
            distance_top = py - y1
            distance_bottom = y2 - py

            if distance_top <= tolerance and oy < py:
                return True

            if distance_bottom <= tolerance and oy > py:
                return True

            return False

        # Endpoint is ABOVE bbox (approaches from above -> other endpoint is higher up)
        if py < y1:
            if y1 - py <= tolerance and oy < py:
                return True

        # Endpoint is BELOW bbox (approaches from below -> other endpoint is further below)
        if py > y2:
            if py - y2 <= tolerance and oy > py:
                return True

    return False


def create_debug_image(image_path: str, lines, output_path: str):
    """Draw detected line candidates over the original image."""

    image = cv2.imread(image_path)

    if image is None:
        raise FileNotFoundError(
            f"Could not read image: {image_path}"
        )

    for line in lines:
        (x1, y1), (x2, y2) = line["points"]

        cv2.line(
            image,
            (x1, y1),
            (x2, y2),
            (0, 0, 255),
            2,
        )

    output_path = Path(output_path)
    output_path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    cv2.imwrite(
        str(output_path),
        image,
    )

    print(f"Debug image saved: {output_path}")


def save_lines(lines, output_path: str):
    """Save detected lines to lines.json."""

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
            lines,
            file,
            indent=2,
        )

    print(f"Lines detected: {len(lines)}")
    print(f"Lines saved: {output_path}")


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(
        description="Detect lines from a P&ID image."
    )

    parser.add_argument(
        "--input",
        required=True,
        help="Path to P&ID page image.",
    )

    parser.add_argument(
        "--output",
        required=True,
        help="Path to output lines.json.",
    )

    parser.add_argument(
        "--page",
        type=int,
        default=1,
        help="Page number.",
    )

    args = parser.parse_args()

    lines = detect_lines(
        args.input,
        args.page,
    )

    image = cv2.imread(args.input)

    if image is None:
        raise FileNotFoundError(
            f"Could not read image: {args.input}"
        )

    height, width = image.shape[:2]

    lines = filter_line_candidates(
        lines,
        width,
        height,
    )

    lines = merge_line_segments(
        lines
    )

    save_lines(
        lines,
        args.output,
    )
