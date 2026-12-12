import json
import math
from pathlib import Path

p = Path("data/intermediate/076aef55-2ed3-42f8-a112-a2b98f64cd20")
lines = json.loads((p / "lines.json").read_text(encoding="utf-8"))
symbols = json.loads((p / "symbols.json").read_text(encoding="utf-8"))
associations = json.loads((p / "associations.json").read_text(encoding="utf-8"))

associated_line_ids = {
    a["source_id"]
    for a in associations
    if a.get("relation") in ("connects_from", "connects_to")
}

print("SYMBOLS AND NEARBY LINE ENDPOINTS")

for symbol in symbols:
    x1, y1, x2, y2 = symbol["bbox"]
    nearby = []

    for line in lines:
        if line["id"] not in associated_line_ids:
            continue

        for index, point in enumerate(line["points"]):
            x, y = point
            dx = max(x1 - x, 0, x - x2)
            dy = max(y1 - y, 0, y - y2)
            distance = math.hypot(dx, dy)

            if distance <= 40:
                nearby.append(
                    (line["id"], index, point, round(distance, 1))
                )

    print(
        symbol["id"],
        symbol.get("class_name"),
        symbol.get("tag"),
        "bbox=", symbol["bbox"],
        "near=", nearby[:15],
    )
