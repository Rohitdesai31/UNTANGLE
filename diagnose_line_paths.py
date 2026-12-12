import json
from pathlib import Path

job = Path("data/intermediate/076aef55-2ed3-42f8-a112-a2b98f64cd20")
lines = json.loads((job / "lines.json").read_text(encoding="utf-8"))
symbols = json.loads((job / "symbols.json").read_text(encoding="utf-8"))

def bbox_of(symbol):
    return symbol["bbox"]

def equipment_between(x1, x2, y, tolerance=15):
    found = []
    for s in symbols:
        if s.get("class_name") not in {"pump", "vessel", "tank"}:
            continue
        a, b, c, d = bbox_of(s)
        if b - tolerance <= y <= d + tolerance:
            if max(min(x1, x2), a) <= min(max(x1, x2), c):
                found.append(s.get("tag") or s["id"])
    return found

horizontal = []
for line in lines:
    (x1, y1), (x2, y2) = line["points"]
    if abs(y2 - y1) <= 10:
        horizontal.append({
            "id": line["id"],
            "left": min(x1, x2),
            "right": max(x1, x2),
            "y": round((y1 + y2) / 2, 1),
        })

print("=== ALIGNED HORIZONTAL SEGMENT PAIRS ===")
for i, a in enumerate(horizontal):
    for b in horizontal[i + 1:]:
        if abs(a["y"] - b["y"]) > 10:
            continue

        left, right = sorted([a, b], key=lambda z: z["left"])
        gap = left["right"] - right["left"]
        if gap >= 0:
            continue

        gap = -gap
        if gap > 160:
            continue

        equipment = equipment_between(
            left["right"], right["left"], (left["y"] + right["y"]) / 2
        )

        print(
            f'{left["id"]} -> {right["id"]}: '
            f'y={left["y"]}/{right["y"]}, gap={gap}px, '
            f'equipment_in_gap={equipment or "none detected"}'
        )
