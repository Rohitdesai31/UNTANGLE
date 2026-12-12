from __future__ import annotations

import json
import re
from pathlib import Path

import pandas as pd

from m1_vision.tag_normalizer import clean_tag


REQUIRED_COLUMNS = {
    "Tag",
    "Description",
    "Type",
    "Process Variable",
    "Loop / Number",
}

COLUMN_ALIASES = {
    "tag": "Tag",
    "tag id": "Tag",
    "tag_id": "Tag",
    "tag no": "Tag",
    "tag_no": "Tag",
    "tag number": "Tag",
    "instrument tag": "Tag",
    "equipment tag": "Tag",
    "description": "Description",
    "desc": "Description",
    "service": "Description",
    "type": "Type",
    "io type": "Type",
    "i/o type": "Type",
    "signal type": "Type",
    "category": "Type",
    "process variable": "Process Variable",
    "variable": "Process Variable",
    "pv": "Process Variable",
    "loop / number": "Loop / Number",
    "loop/number": "Loop / Number",
    "loop number": "Loop / Number",
    "loop": "Loop",
    "expected status": "Expected Status",
    "status": "Expected Status",
}


def _normalize_header(col: object) -> str:
    text = re.sub(r"\s+", " ", str(col or "").strip().lower())
    return COLUMN_ALIASES.get(text, str(col or "").strip())


def parse_io_excel(input_path: str, output_path: str):
    """Parse an IO Excel file (.xlsx or .xls) and save a normalized io_list.json."""

    input_file = Path(input_path)
    output_file = Path(output_path)

    if not input_file.exists():
        raise FileNotFoundError(
            f"IO Excel file not found: {input_file}"
        )

    try:
        df = pd.read_excel(input_file)
    except Exception as exc:
        raise ValueError(
            f"Unable to read IO Excel file '{input_file.name}': {exc}"
        ) from exc

    if df.empty and len(df.columns) == 0:
        raise ValueError("IO Excel file contains no columns or rows.")

    df = df.rename(columns={col: _normalize_header(col) for col in df.columns})

    if "Tag" not in df.columns:
        raise ValueError(
            "Missing required 'Tag' column in IO Excel file. "
            f"Found columns: {list(df.columns)}"
        )

    io_list = []

    for _, row in df.iterrows():
        raw_tag = row.get("Tag")
        if pd.isna(raw_tag):
            continue
        tag_str = clean_tag(str(raw_tag))
        if not tag_str or tag_str.upper() == "NAN":
            continue

        raw_type = row.get("Type") if "Type" in df.columns else None
        item_type = (
            str(raw_type).strip()
            if raw_type is not None and not pd.isna(raw_type) and str(raw_type).strip()
            else "Unknown"
        )

        raw_desc = row.get("Description") if "Description" in df.columns else None
        description = (
            str(raw_desc).strip()
            if raw_desc is not None and not pd.isna(raw_desc)
            else ""
        )

        if "Process Variable" in df.columns and "Loop / Number" in df.columns:
            pv = "" if pd.isna(row.get("Process Variable")) else str(row.get("Process Variable")).strip()
            loop_num = "" if pd.isna(row.get("Loop / Number")) else str(row.get("Loop / Number")).strip()
            loop = f"{pv} {loop_num}".strip()
        elif "Loop" in df.columns:
            raw_loop = row.get("Loop")
            loop = "" if pd.isna(raw_loop) else str(raw_loop).strip()
        else:
            loop = ""

        if "Expected Status" in df.columns and not pd.isna(row.get("Expected Status")):
            expected_status = str(row.get("Expected Status")).strip() or "Expected"
        else:
            expected_status = "Expected"

        io_list.append({
            "tag": tag_str,
            "type": item_type,
            "description": description,
            "loop": loop,
            "expected_status": expected_status,
        })

    if not io_list:
        raise ValueError("IO Excel file contains no valid tag rows.")

    output_file.parent.mkdir(parents=True, exist_ok=True)

    with open(output_file, "w", encoding="utf-8") as file:
        json.dump(io_list, file, indent=2, ensure_ascii=False)

    print(f"IO entries parsed: {len(io_list)}")
    print(f"IO list saved: {output_file}")

    return io_list
