import json
from pathlib import Path
from math import hypot

job = Path("data/intermediate/076aef55-2ed3-42f8-a112-a2b98f64cd20")
lines = json.loads((job / "lines.json").read_text(encoding="utf-8"))
symbols = json.loads((job / "symbols.json").read_text(encoding="utf-8"))

def distance_to_box(point, box):
    x, y = point
    x1, y1, x2, y2 = box
    dx = max(x1 - x, 0, x - x2)
    dy = max(y1 - y, 0, y - y2)
    return round(hypot(dx, dy), 1)

print("\n=== SYMBOLS ===")
for s in symbols:
    print(s["id"], s.get("tag"), s.get("class_name"), s["bbox"])

print("\n=== LINES AND NEAREST SYMBOLS ===")
for line in lines:
    a, b = line["points"]
    nearest = []
    for s in symbols:
        da = distance_to_box(a, s["bbox"])
        db = distance_to_box(b, s["bbox"])
        nearest.append((min(da, db), s.get("tag") or s["id"], da, db))
    nearest.sort()
    print(
        line["id"],
        "points=", line["points"],
        "type=", line.get("line_type"),
        "nearest=", [
            {"symbol": tag, "endpoint_a_dist": da,
             "endpoint_b_dist": db}
            for _, tag, da, db in nearest[:3]
        ]
    )

print("\n=== LINES WITH TWO NEARBY SYMBOLS ===")
for line in lines:
    a, b = line["points"]
    matches = []
    for s in symbols:
        da = distance_to_box(a, s["bbox"])
        db = distance_to_box(b, s["bbox"])
        if da <= 40 or db <= 40:
            matches.append(
                (s.get("tag") or s["id"], da, db)
            )
    if len(matches) >= 2:
        print(line["id"], matches)
