from __future__ import annotations

import json
import re
from pathlib import Path


SAFE_JOB_ID_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,127}$")

REQUIRED_M1_FILES = (
    "symbols.json",
    "ocr.json",
    "lines.json",
    "associations.json",
    "io_list.json",
)

REQUIRED_OUTPUT_FILES = (
    "graph.json",
    "graph_simple.json",
    "mapping.json",
    "audit.json",
    "sketch.svg",
)


def validate_job_id(job_id: str) -> str:
    """Validate that a job_id is safe and cannot traverse directories."""
    if not isinstance(job_id, str) or not SAFE_JOB_ID_PATTERN.fullmatch(job_id):
        raise ValueError(f"Invalid job identifier: '{job_id}'.")
    return job_id


def find_missing_files(directory: Path, filenames: tuple[str, ...] | list[str]) -> list[str]:
    """Return missing or empty filenames inside a job directory."""
    missing: list[str] = []
    for filename in filenames:
        path = directory / filename
        if not path.is_file() or path.stat().st_size == 0:
            missing.append(filename)
    return missing


def validate_json_file(path: Path) -> bool:
    """Return True when a JSON file exists, is non-empty, and parses cleanly."""
    if not path.is_file() or path.stat().st_size == 0:
        return False
    try:
        with path.open("r", encoding="utf-8") as file:
            json.load(file)
        return True
    except (json.JSONDecodeError, OSError):
        return False

