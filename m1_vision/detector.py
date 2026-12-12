from __future__ import annotations

import os
import tempfile
from pathlib import Path
from threading import Lock

# Ensure Ultralytics can initialize its settings file even in sandboxed environments.
if "YOLO_CONFIG_DIR" not in os.environ:
    default_cfg_dir = Path.home() / "AppData" / "Roaming" / "Ultralytics"
    try:
        default_cfg_dir.mkdir(parents=True, exist_ok=True)
        probe = default_cfg_dir / ".write_probe"
        probe.write_text("ok", encoding="utf-8")
        probe.unlink(missing_ok=True)
    except OSError:
        fallback_cfg_dir = Path(tempfile.gettempdir()) / "untangle_ultralytics"
        fallback_cfg_dir.mkdir(parents=True, exist_ok=True)
        os.environ["YOLO_CONFIG_DIR"] = str(fallback_cfg_dir)

from ultralytics import YOLO


CLASS_NAMES = {
    0: "pump",
    1: "tank",
    2: "vessel",
    3: "heat_exchanger",
    4: "compressor",
    5: "motor",
    6: "valve",
    7: "instrument",
}

_MODEL_CACHE: dict[str, YOLO] = {}
_MODEL_LOCK = Lock()


def _get_model(model_path: Path) -> YOLO:
    """Load and cache the YOLO model instance per weights path."""
    resolved = str(model_path.resolve())
    with _MODEL_LOCK:
        model = _MODEL_CACHE.get(resolved)
        if model is None:
            model = YOLO(resolved)
            _MODEL_CACHE[resolved] = model
        return model


def _calculate_iou(box_a, box_b):
    """Calculate intersection over union for two bounding boxes."""

    ax1, ay1, ax2, ay2 = box_a
    bx1, by1, bx2, by2 = box_b

    ix1 = max(ax1, bx1)
    iy1 = max(ay1, by1)
    ix2 = min(ax2, bx2)
    iy2 = min(ay2, by2)

    intersection_width = max(0, ix2 - ix1)
    intersection_height = max(0, iy2 - iy1)
    intersection = intersection_width * intersection_height

    area_a = max(0, ax2 - ax1) * max(0, ay2 - ay1)
    area_b = max(0, bx2 - bx1) * max(0, by2 - by1)

    union = area_a + area_b - intersection

    if union <= 0:
        return 0.0

    return intersection / union


def _remove_duplicate_tank_vessel_detections(symbols):
    """
    Remove highly overlapping tank/vessel detections.

    Keep the higher-confidence detection when a tank and vessel
    prediction describe almost exactly the same region.
    """

    removed_ids = set()

    for i, first in enumerate(symbols):
        if first["id"] in removed_ids:
            continue

        for second in symbols[i + 1:]:
            if second["id"] in removed_ids:
                continue

            class_pair = {
                first["class_name"],
                second["class_name"],
            }

            # Do not suppress other equipment or instruments.
            if class_pair != {"tank", "vessel"}:
                continue

            iou = _calculate_iou(
                first["bbox"],
                second["bbox"],
            )

            if iou >= 0.85:
                if first["confidence"] >= second["confidence"]:
                    removed_ids.add(second["id"])
                else:
                    removed_ids.add(first["id"])
                    break

    filtered_symbols = [
        symbol
        for symbol in symbols
        if symbol["id"] not in removed_ids
    ]

    # Assign consecutive IDs after filtering.
    for index, symbol in enumerate(filtered_symbols, start=1):
        symbol["id"] = f"SYM-{index:03d}"

    return filtered_symbols


def detect_symbols(
    image_path: str,
    model_path: str,
    page: int,
):
    """Detect P&ID symbols in a page image using the trained YOLO model."""

    image_path = Path(image_path)
    model_path = Path(model_path)

    if not image_path.exists():
        raise FileNotFoundError(f"Image not found: {image_path}")

    if not model_path.exists():
        raise FileNotFoundError(f"Model not found: {model_path}")

    model = _get_model(model_path)

    results = model.predict(
        source=str(image_path),
        imgsz=1280,
        conf=0.25,
        max_det=500,
        verbose=False,
    )

    symbols = []

    for result in results:
        boxes = result.boxes

        for box in boxes:
            class_id = int(box.cls[0])

            if class_id not in CLASS_NAMES:
                continue

            confidence = float(box.conf[0])
            x1, y1, x2, y2 = box.xyxy[0].tolist()

            symbols.append({
                "id": f"SYM-{len(symbols) + 1:03d}",
                "class_name": CLASS_NAMES[class_id],
                "tag": None,
                "bbox": [
                    round(x1),
                    round(y1),
                    round(x2),
                    round(y2),
                ],
                "confidence": round(confidence, 3),
                "page": page,
            })

    symbols = _remove_duplicate_tank_vessel_detections(symbols)

    return symbols
