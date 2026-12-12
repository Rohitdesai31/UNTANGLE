from __future__ import annotations

import json
from pathlib import Path

from fastapi import APIRouter, BackgroundTasks, HTTPException, status

from api.services.job_service import job_service
from api.services.pipeline_service import PipelineStageError, pipeline_service
from api.services.validation_service import validate_job_id
from shared.schemas import Job


PROJECT_ROOT = Path(__file__).resolve().parents[2]
BASE_OUTPUT_DIR = PROJECT_ROOT / "data" / "outputs"


router = APIRouter(
    prefix="/jobs",
    tags=["jobs"],
)


def _write_error_artifact(
    job_id: str,
    stage: str,
    error_message: str,
) -> None:
    output_dir = BASE_OUTPUT_DIR / job_id
    output_dir.mkdir(parents=True, exist_ok=True)

    error_path = output_dir / "error.json"

    error_data = {
        "job_id": job_id,
        "stage": stage,
        "message": error_message,
    }

    with error_path.open("w", encoding="utf-8") as file:
        json.dump(error_data, file, indent=2)


def _clear_error_artifact(job_id: str) -> None:
    error_path = BASE_OUTPUT_DIR / job_id / "error.json"
    if error_path.is_file():
        error_path.unlink()


def _run_pipeline_sync(job_id: str) -> dict:
    result = pipeline_service.process_job(job_id)
    partial = bool(result.get("summary", {}).get("partial_output", False))
    job_service.update_status(
        job_id,
        "completed",
        "UNTANGLE processing completed successfully.",
        stage="completed",
        error=None,
        partial_output=partial,
    )
    return result


def _run_pipeline_background(job_id: str) -> None:
    try:
        _run_pipeline_sync(job_id)
    except PipelineStageError as exc:
        _write_error_artifact(
            job_id=job_id,
            stage=exc.stage,
            error_message=exc.message,
        )
        job_service.update_status(
            job_id,
            "failed",
            "UNTANGLE processing failed.",
            stage=exc.stage,
            error=exc.message,
        )
    except FileNotFoundError as exc:
        _write_error_artifact(
            job_id=job_id,
            stage="input",
            error_message=str(exc),
        )
        job_service.update_status(
            job_id,
            "failed",
            "UNTANGLE processing failed.",
            stage="input",
            error=str(exc),
        )
    except ValueError as exc:
        _write_error_artifact(
            job_id=job_id,
            stage="validation",
            error_message=str(exc),
        )
        job_service.update_status(
            job_id,
            "failed",
            "UNTANGLE processing failed.",
            stage="validation",
            error=str(exc),
        )
    except Exception as exc:
        _write_error_artifact(
            job_id=job_id,
            stage="pipeline",
            error_message=str(exc),
        )
        job_service.update_status(
            job_id,
            "failed",
            "UNTANGLE processing failed.",
            stage="pipeline",
            error=str(exc),
        )


@router.post(
    "",
    response_model=Job,
    status_code=status.HTTP_201_CREATED,
)
def create_job() -> Job:
    """
    Create a new UNTANGLE processing job.
    """
    return job_service.create_job()


@router.get("")
def list_jobs(
    status: str | None = None,
    limit: int = 8,
) -> dict:
    """
    List recent UNTANGLE jobs ordered newest-first.
    """
    jobs = job_service.list_jobs(limit=limit, status_filter=status)
    return {
        "jobs": [job.model_dump() for job in jobs],
        "count": len(jobs),
    }


@router.get(
    "/{job_id}/status",
    response_model=Job,
)
def get_job_status(job_id: str) -> Job:
    """
    Get the current status of a processing job.
    """
    try:
        validate_job_id(job_id)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    job = job_service.get_job(job_id)

    if job is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Job '{job_id}' was not found.",
        )

    return job


@router.get("/{job_id}/error")
def get_job_error(job_id: str) -> dict:
    """
    Return the recorded error artifact for a failed job, if present.
    """
    try:
        validate_job_id(job_id)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    error_path = BASE_OUTPUT_DIR / job_id / "error.json"
    if not error_path.is_file():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No error report found for job '{job_id}'.",
        )

    with error_path.open("r", encoding="utf-8") as file:
        return json.load(file)


@router.post(
    "/{job_id}/process-async",
    status_code=status.HTTP_202_ACCEPTED,
)
def process_job_async(
    job_id: str,
    background_tasks: BackgroundTasks,
) -> dict:
    try:
        validate_job_id(job_id)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    job = job_service.get_job(job_id)

    if job is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Job '{job_id}' was not found.",
        )

    _clear_error_artifact(job_id)

    job_service.update_status(
        job_id,
        "processing",
        "UNTANGLE processing started.",
        stage="vision",
        error=None,
    )

    background_tasks.add_task(_run_pipeline_background, job_id)
    return {
        "job_id": job_id,
        "status": "processing",
        "message": "UNTANGLE processing started in background.",
    }


@router.post(
    "/{job_id}/process",
)
def process_job(job_id: str) -> dict:
    try:
        validate_job_id(job_id)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    job = job_service.get_job(job_id)

    if job is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Job '{job_id}' was not found.",
        )

    _clear_error_artifact(job_id)

    job_service.update_status(
        job_id,
        "processing",
        "UNTANGLE processing started.",
        stage="vision",
        error=None,
    )

    try:
        return _run_pipeline_sync(job_id)

    except PipelineStageError as exc:
        _write_error_artifact(
            job_id=job_id,
            stage=exc.stage,
            error_message=exc.message,
        )

        job_service.update_status(
            job_id,
            "failed",
            "UNTANGLE processing failed.",
            stage=exc.stage,
            error=exc.message,
        )

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="UNTANGLE processing failed. Check the job error report.",
        ) from exc

    except FileNotFoundError as exc:
        _write_error_artifact(
            job_id=job_id,
            stage="input",
            error_message=str(exc),
        )

        job_service.update_status(
            job_id,
            "failed",
            "UNTANGLE processing failed.",
            stage="input",
            error=str(exc),
        )

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="UNTANGLE processing failed. Check the job error report.",
        ) from exc

    except ValueError as exc:
        _write_error_artifact(
            job_id=job_id,
            stage="validation",
            error_message=str(exc),
        )

        job_service.update_status(
            job_id,
            "failed",
            "UNTANGLE processing failed.",
            stage="validation",
            error=str(exc),
        )

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="UNTANGLE processing failed. Check the job error report.",
        ) from exc

    except Exception as exc:
        _write_error_artifact(
            job_id=job_id,
            stage="pipeline",
            error_message=str(exc),
        )

        job_service.update_status(
            job_id,
            "failed",
            "UNTANGLE processing failed.",
            stage="pipeline",
            error=str(exc),
        )

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="UNTANGLE processing failed. Check the job error report.",
        ) from exc
