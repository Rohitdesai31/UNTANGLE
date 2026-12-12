from __future__ import annotations

import json
from pathlib import Path

from fastapi import APIRouter, HTTPException, status
from fastapi.responses import FileResponse

from api.services.validation_service import (
    REQUIRED_M1_FILES,
    REQUIRED_OUTPUT_FILES,
    find_missing_files,
    validate_job_id,
)


PROJECT_ROOT = Path(__file__).resolve().parents[2]
BASE_OUTPUT_DIR = PROJECT_ROOT / "data" / "outputs"
BASE_INTERMEDIATE_DIR = PROJECT_ROOT / "data" / "intermediate"
BASE_UPLOAD_DIR = PROJECT_ROOT / "data" / "uploads"


router = APIRouter(
    prefix="/jobs",
    tags=["results"],
)


def _ensure_valid_job_id(job_id: str) -> None:
    try:
        validate_job_id(job_id)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc


@router.get("/{job_id}/results")
def get_job_results(job_id: str) -> dict:
    """
    Return generated results for a completed UNTANGLE job.
    """
    _ensure_valid_job_id(job_id)

    output_dir = BASE_OUTPUT_DIR / job_id
    upload_dir = BASE_UPLOAD_DIR / job_id
    intermediate_dir = BASE_INTERMEDIATE_DIR / job_id

    error_path = output_dir / "error.json"
    if error_path.is_file():
        try:
            error_data = json.loads(error_path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            error_data = {"stage": "pipeline", "message": "Processing failed."}
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "message": error_data.get("message") or "Job processing failed.",
                "stage": error_data.get("stage") or "pipeline",
            },
        )

    if not output_dir.exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Results for job '{job_id}' were not found.",
        )

    # Guard against stale/fixture outputs when an uploaded P&ID has missing M1 detections.
    if (upload_dir / "pid.pdf").is_file():
        missing_m1 = find_missing_files(intermediate_dir, REQUIRED_M1_FILES)
        if missing_m1:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail={
                    "message": "Job results are invalid: mandatory M1 detection files are missing.",
                    "missing_files": missing_m1,
                },
            )

    missing_files = find_missing_files(output_dir, REQUIRED_OUTPUT_FILES)
    if missing_files:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "message": "Job results are incomplete.",
                "missing_files": missing_files,
            },
        )

    with (output_dir / "graph.json").open("r", encoding="utf-8") as file:
        graph = json.load(file)

    with (output_dir / "graph_simple.json").open("r", encoding="utf-8") as file:
        graph_simple = json.load(file)

    with (output_dir / "mapping.json").open("r", encoding="utf-8") as file:
        mapping = json.load(file)

    with (output_dir / "audit.json").open("r", encoding="utf-8") as file:
        audit = json.load(file)

    return {
        "job_id": job_id,
        "status": "completed",
        "results": {
            "graph": graph,
            "graph_simple": graph_simple,
            "mapping": mapping,
            "audit": audit,
            "sketch_path": str(output_dir / "sketch.svg"),
        },
    }


@router.get("/{job_id}/sketch")
def get_job_sketch(job_id: str) -> FileResponse:
    """
    Return the generated simplified process sketch as an SVG file.
    """
    _ensure_valid_job_id(job_id)
    sketch_path = BASE_OUTPUT_DIR / job_id / "sketch.svg"

    if not sketch_path.exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Sketch for job '{job_id}' was not found.",
        )

    return FileResponse(
        path=sketch_path,
        media_type="image/svg+xml",
        filename="UNTANGLE_Simplified_Sketch.svg",
        content_disposition_type="attachment",
    )


@router.get("/{job_id}/pid")
def get_job_pid(job_id: str) -> FileResponse:
    _ensure_valid_job_id(job_id)
    pid_path = BASE_UPLOAD_DIR / job_id / "pid.pdf"

    if not pid_path.exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"P&ID for job '{job_id}' was not found.",
        )

    return FileResponse(
        path=pid_path,
        media_type="application/pdf",
        filename="pid.pdf",
        content_disposition_type="inline",
    )


@router.get("/{job_id}/audit")
def get_job_audit(job_id: str) -> FileResponse:
    """
    Download the audit report for a completed job.
    """
    _ensure_valid_job_id(job_id)
    audit_path = BASE_OUTPUT_DIR / job_id / "audit.json"

    if not audit_path.exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Audit report for job '{job_id}' was not found.",
        )

    return FileResponse(
        path=audit_path,
        media_type="application/json",
        filename="audit.json",
        content_disposition_type="attachment",
    )


@router.get("/{job_id}/graph")
def get_job_graph(job_id: str) -> FileResponse:
    """
    Download the original process graph.
    """
    _ensure_valid_job_id(job_id)
    graph_path = BASE_OUTPUT_DIR / job_id / "graph.json"

    if not graph_path.exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Graph for job '{job_id}' was not found.",
        )

    return FileResponse(
        path=graph_path,
        media_type="application/json",
        filename="graph.json",
        content_disposition_type="attachment",
    )


@router.get("/{job_id}/graph-simple")
def get_job_simple_graph(job_id: str) -> FileResponse:
    """
    Download the simplified process graph.
    """
    _ensure_valid_job_id(job_id)
    graph_path = BASE_OUTPUT_DIR / job_id / "graph_simple.json"

    if not graph_path.exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Simplified graph for job '{job_id}' was not found.",
        )

    return FileResponse(
        path=graph_path,
        media_type="application/json",
        filename="graph_simple.json",
        content_disposition_type="attachment",
    )


@router.get("/{job_id}/mapping")
def get_job_mapping(job_id: str) -> FileResponse:
    """
    Download original-to-simplified element mappings.
    """
    _ensure_valid_job_id(job_id)
    mapping_path = BASE_OUTPUT_DIR / job_id / "mapping.json"

    if not mapping_path.exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Mapping for job '{job_id}' was not found.",
        )

    return FileResponse(
        path=mapping_path,
        media_type="application/json",
        filename="mapping.json",
        content_disposition_type="attachment",
    )
