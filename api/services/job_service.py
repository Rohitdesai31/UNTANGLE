from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from threading import Lock
from uuid import uuid4

from api.services.validation_service import (
    REQUIRED_M1_FILES,
    REQUIRED_OUTPUT_FILES,
    SAFE_JOB_ID_PATTERN,
    find_missing_files,
)
from shared.schemas import Job


PROJECT_ROOT = Path(__file__).resolve().parents[2]
BASE_JOBS_DIR = PROJECT_ROOT / "data" / "jobs"
BASE_UPLOAD_DIR = PROJECT_ROOT / "data" / "uploads"
BASE_INTERMEDIATE_DIR = PROJECT_ROOT / "data" / "intermediate"
BASE_OUTPUT_DIR = PROJECT_ROOT / "data" / "outputs"


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class JobService:
    """
    Persistent job manager for the UNTANGLE API.

    Stores job metadata in memory and persists each job record under
    data/jobs/<job_id>.json so statuses survive API restarts.
    Also reconstructs honest status for legacy jobs on disk.
    """

    def __init__(self) -> None:
        self._jobs: dict[str, Job] = {}
        self._lock = Lock()

    def _job_file(self, job_id: str) -> Path:
        return BASE_JOBS_DIR / f"{job_id}.json"

    def _save_job(self, job: Job) -> None:
        BASE_JOBS_DIR.mkdir(parents=True, exist_ok=True)
        path = self._job_file(job.id)
        tmp_path = path.with_suffix(".json.tmp")
        with tmp_path.open("w", encoding="utf-8") as file:
            json.dump(job.model_dump(), file, indent=2, ensure_ascii=False)
        tmp_path.replace(path)

    def _load_job_from_disk(self, job_id: str) -> Job | None:
        if not SAFE_JOB_ID_PATTERN.fullmatch(job_id):
            return None

        path = self._job_file(job_id)
        if path.is_file():
            try:
                with path.open("r", encoding="utf-8") as file:
                    data = json.load(file)
                return Job.model_validate(data)
            except (json.JSONDecodeError, OSError, ValueError):
                pass

        return self._reconstruct_legacy_job(job_id)

    def _reconstruct_legacy_job(self, job_id: str) -> Job | None:
        upload_dir = BASE_UPLOAD_DIR / job_id
        intermediate_dir = BASE_INTERMEDIATE_DIR / job_id
        output_dir = BASE_OUTPUT_DIR / job_id

        if not (upload_dir.exists() or intermediate_dir.exists() or output_dir.exists()):
            return None

        error_path = output_dir / "error.json"
        if error_path.is_file():
            try:
                error_data = json.loads(error_path.read_text(encoding="utf-8"))
                return Job(
                    id=job_id,
                    status="failed",
                    message=error_data.get("message") or "UNTANGLE processing failed.",
                    stage=error_data.get("stage") or "pipeline",
                    error=error_data.get("message"),
                )
            except (json.JSONDecodeError, OSError):
                return Job(
                    id=job_id,
                    status="failed",
                    message="UNTANGLE processing failed.",
                    stage="pipeline",
                )

        has_pid = (upload_dir / "pid.pdf").is_file()
        missing_outputs = find_missing_files(output_dir, REQUIRED_OUTPUT_FILES)

        if has_pid:
            missing_m1 = find_missing_files(intermediate_dir, REQUIRED_M1_FILES)
            if missing_m1:
                # Never report a job with uploaded P&ID and missing M1 detections as completed.
                if output_dir.exists() or (intermediate_dir / "m1_input.json").is_file():
                    return Job(
                        id=job_id,
                        status="failed",
                        stage="vision",
                        message=(
                            "M1 detection outputs are missing: "
                            + ", ".join(missing_m1)
                        ),
                        error=(
                            "Incomplete processing: missing M1 detection outputs ("
                            + ", ".join(missing_m1)
                            + ")."
                        ),
                    )
                return Job(
                    id=job_id,
                    status="uploaded",
                    stage="upload",
                    message="Files uploaded and ready for processing.",
                )

        if not missing_outputs:
            partial_output = False
            validation_path = output_dir / "validation.json"
            if validation_path.is_file():
                try:
                    val_data = json.loads(validation_path.read_text(encoding="utf-8"))
                    partial_output = bool(val_data.get("partial_output"))
                except (json.JSONDecodeError, OSError):
                    pass
            return Job(
                id=job_id,
                status="completed",
                stage="completed",
                message="UNTANGLE processing completed successfully.",
                partial_output=partial_output,
            )

        if (upload_dir / "pid.pdf").is_file():
            return Job(
                id=job_id,
                status="uploaded",
                stage="upload",
                message="Files uploaded and ready for processing.",
            )

        return Job(
            id=job_id,
            status="created",
            stage="created",
            message="Job record restored from workspace.",
        )

    def create_job(self) -> Job:
        now = _utc_now_iso()
        job = Job(
            id=str(uuid4()),
            status="created",
            message="Job created successfully.",
            stage="created",
            created_at=now,
            updated_at=now,
        )

        with self._lock:
            self._jobs[job.id] = job
            self._save_job(job)

        return job

    def get_job(self, job_id: str) -> Job | None:
        if not isinstance(job_id, str) or not SAFE_JOB_ID_PATTERN.fullmatch(job_id):
            return None

        with self._lock:
            job = self._jobs.get(job_id)
            if job is not None:
                return job

            loaded = self._load_job_from_disk(job_id)
            if loaded is not None:
                self._jobs[job_id] = loaded
            return loaded

    def list_jobs(
        self,
        limit: int = 10,
        status_filter: str | None = None,
    ) -> list[Job]:
        """List persisted and legacy jobs ordered newest-first."""
        safe_limit = max(1, min(int(limit), 50))
        candidate_ids: list[tuple[float, str]] = []
        seen_ids: set[str] = set()

        if BASE_JOBS_DIR.is_dir():
            for path in BASE_JOBS_DIR.glob("*.json"):
                job_id = path.stem
                if SAFE_JOB_ID_PATTERN.fullmatch(job_id) and job_id not in seen_ids:
                    seen_ids.add(job_id)
                    try:
                        mtime = path.stat().st_mtime
                    except OSError:
                        mtime = 0.0
                    candidate_ids.append((mtime, job_id))

        if BASE_OUTPUT_DIR.is_dir():
            for path in BASE_OUTPUT_DIR.iterdir():
                if path.is_dir():
                    job_id = path.name
                    if SAFE_JOB_ID_PATTERN.fullmatch(job_id) and job_id not in seen_ids:
                        seen_ids.add(job_id)
                        try:
                            mtime = path.stat().st_mtime
                        except OSError:
                            mtime = 0.0
                        candidate_ids.append((mtime, job_id))

        candidate_ids.sort(key=lambda item: item[0], reverse=True)

        jobs: list[tuple[str, float, Job]] = []
        for mtime, job_id in candidate_ids:
            job = self.get_job(job_id)
            if job is None:
                continue
            if status_filter and job.status != status_filter:
                continue
            sort_key = job.updated_at or job.created_at or ""
            jobs.append((sort_key, mtime, job))

        jobs.sort(key=lambda entry: (entry[0], entry[1]), reverse=True)
        return [entry[2] for entry in jobs[:safe_limit]]

    def update_status(
        self,
        job_id: str,
        status: str,
        message: str | None = None,
        stage: str | None = None,
        error: str | None = None,
        partial_output: bool | None = None,
    ) -> Job | None:
        with self._lock:
            job = self._jobs.get(job_id)
            if job is None:
                job = self._load_job_from_disk(job_id)

            if job is None:
                return None

            updated_job = Job(
                id=job.id,
                status=status,
                message=message if message is not None else job.message,
                stage=stage if stage is not None else job.stage,
                error=error if error is not None else (None if status != "failed" else job.error),
                created_at=job.created_at or _utc_now_iso(),
                updated_at=_utc_now_iso(),
                partial_output=(
                    partial_output
                    if partial_output is not None
                    else job.partial_output
                ),
            )

            self._jobs[job_id] = updated_job
            self._save_job(updated_job)

            return updated_job


job_service = JobService()
