from __future__ import annotations

import json
from pathlib import Path

import pymupdf
from fastapi import APIRouter, HTTPException, status
from fastapi.responses import FileResponse
from PIL import Image

from api.services.validation_service import validate_job_id


PROJECT_ROOT = Path(__file__).resolve().parents[2]
UPLOAD_DIR = PROJECT_ROOT / "data" / "uploads"
INTERMEDIATE_DIR = PROJECT_ROOT / "data" / "intermediate"

RENDER_SCALE = 2


router = APIRouter(
    prefix="/jobs",
    tags=["analysis"],
)


def _ensure_valid_job_id(job_id: str) -> None:
    try:
        validate_job_id(job_id)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc


def get_pid_path(job_id: str) -> Path:
    return UPLOAD_DIR / job_id / "pid.pdf"


def get_intermediate_dir(job_id: str) -> Path:
    return INTERMEDIATE_DIR / job_id


def _load_required_json(path: Path) -> list | dict | None:
    if not path.is_file() or path.stat().st_size == 0:
        return None
    try:
        with path.open("r", encoding="utf-8") as file:
            return json.load(file)
    except (json.JSONDecodeError, OSError):
        return None


def _find_rendered_page_image(intermediate_dir: Path, page_number: int) -> Path | None:
    candidates = [
        intermediate_dir / f"page_{page_number}.png",
        intermediate_dir / "pages" / f"page_{page_number}.png",
    ]
    for candidate in candidates:
        if candidate.is_file() and candidate.stat().st_size > 0:
            return candidate
    return None


@router.get("/{job_id}/analysis")
def get_analysis(job_id: str) -> dict:
    _ensure_valid_job_id(job_id)
    pid_path = get_pid_path(job_id)

    if not pid_path.exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"P&ID for job '{job_id}' was not found.",
        )

    intermediate_dir = get_intermediate_dir(job_id)

    required_files = {
        "symbols": "symbols.json",
        "ocr": "ocr.json",
        "lines": "lines.json",
    }

    loaded: dict[str, list | dict] = {}
    missing_or_invalid: list[str] = []

    for key, filename in required_files.items():
        data = _load_required_json(intermediate_dir / filename)
        if data is None:
            missing_or_invalid.append(filename)
        else:
            loaded[key] = data

    if missing_or_invalid:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "message": (
                    "P&ID analysis outputs are missing or incomplete: "
                    + ", ".join(missing_or_invalid)
                ),
                "missing_files": missing_or_invalid,
            },
        )

    associations = _load_required_json(intermediate_dir / "associations.json")
    if not isinstance(associations, list):
        associations = []

    lines = loaded["lines"] if isinstance(loaded["lines"], list) else []
    line_counts = {
        "total": len(lines),
        "process": sum(1 for line in lines if line.get("line_type") == "process"),
        "instrument": sum(1 for line in lines if line.get("line_type") == "instrument"),
        "unknown": sum(
            1
            for line in lines
            if line.get("line_type") not in ("process", "instrument")
        ),
    }

    return {
        "job_id": job_id,
        "symbols": loaded["symbols"],
        "ocr": loaded["ocr"],
        "lines": lines,
        "associations": associations,
        "line_counts": line_counts,
    }


@router.get("/{job_id}/analysis/page/{page_number}")
def get_analysis_page(
    job_id: str,
    page_number: int,
) -> dict:
    _ensure_valid_job_id(job_id)
    pid_path = get_pid_path(job_id)

    if not pid_path.exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"P&ID for job '{job_id}' was not found.",
        )

    if page_number < 1:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Page number must start from 1.",
        )

    document = None

    try:
        document = pymupdf.open(pid_path)
        page_count = len(document)

        if page_number > page_count:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Page {page_number} does not exist.",
            )

        page = document[page_number - 1]
        pdf_width = float(page.rect.width)
        pdf_height = float(page.rect.height)

        # Match the rendered image pixel space used by M1 detections (Matrix(2, 2)).
        width: int
        height: int
        intermediate_dir = get_intermediate_dir(job_id)
        existing_img = _find_rendered_page_image(intermediate_dir, page_number)
        if existing_img is not None:
            with Image.open(existing_img) as img:
                width, height = img.size
        else:
            width = int(round(pdf_width * RENDER_SCALE))
            height = int(round(pdf_height * RENDER_SCALE))

        return {
            "job_id": job_id,
            "page_number": page_number,
            "page_count": page_count,
            "width": width,
            "height": height,
            "pdf_width": pdf_width,
            "pdf_height": pdf_height,
            "scale": RENDER_SCALE,
            "image_url": (
                f"/api/jobs/{job_id}/analysis/"
                f"page/{page_number}/image"
            ),
        }

    except HTTPException:
        raise

    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Unable to read P&ID page: {exc}",
        ) from exc

    finally:
        if document is not None:
            document.close()


@router.get("/{job_id}/analysis/page/{page_number}/image")
def get_analysis_page_image(
    job_id: str,
    page_number: int,
) -> FileResponse:
    _ensure_valid_job_id(job_id)
    pid_path = get_pid_path(job_id)

    if not pid_path.exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"P&ID for job '{job_id}' was not found.",
        )

    if page_number < 1:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Page number must start from 1.",
        )

    intermediate_dir = get_intermediate_dir(job_id)
    existing_img = _find_rendered_page_image(intermediate_dir, page_number)
    if existing_img is not None:
        return FileResponse(
            path=existing_img,
            media_type="image/png",
            filename=f"page_{page_number}.png",
            content_disposition_type="inline",
        )

    output_dir = intermediate_dir / "pages"
    output_dir.mkdir(parents=True, exist_ok=True)
    output_path = output_dir / f"page_{page_number}.png"

    document = None

    try:
        document = pymupdf.open(pid_path)

        if page_number > len(document):
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Page {page_number} does not exist.",
            )

        page = document[page_number - 1]
        matrix = pymupdf.Matrix(RENDER_SCALE, RENDER_SCALE)
        pixmap = page.get_pixmap(matrix=matrix, alpha=False)
        pixmap.save(output_path)

    except HTTPException:
        raise

    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Unable to render P&ID page: {exc}",
        ) from exc

    finally:
        if document is not None:
            document.close()

    return FileResponse(
        path=output_path,
        media_type="image/png",
        filename=f"page_{page_number}.png",
        content_disposition_type="inline",
    )
