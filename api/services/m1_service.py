from __future__ import annotations

import json
from pathlib import Path

from api.services.validation_service import validate_job_id, validate_json_file
from m1_vision.inference import run_m1_pipeline


PROJECT_ROOT = Path(__file__).resolve().parents[2]

BASE_UPLOAD_DIR = PROJECT_ROOT / "data" / "uploads"
BASE_INTERMEDIATE_DIR = PROJECT_ROOT / "data" / "intermediate"
MODEL_PATH = PROJECT_ROOT / "models" / "best.pt"

REQUIRED_OUTPUTS = (
    "pages.json",
    "symbols.json",
    "ocr.json",
    "lines.json",
    "associations.json",
    "io_list.json",
)


def _find_io_file(upload_dir: Path) -> Path | None:
    for filename in ("io_list.xlsx", "io_list.xls"):
        candidate = upload_dir / filename
        if candidate.is_file():
            return candidate
    return None


class M1Service:
    """Run M1 vision processing for an uploaded P&ID job."""

    def prepare_job(self, job_id: str) -> dict:
        validate_job_id(job_id)

        upload_dir = BASE_UPLOAD_DIR / job_id
        intermediate_dir = BASE_INTERMEDIATE_DIR / job_id

        pid_path = upload_dir / "pid.pdf"
        io_path = _find_io_file(upload_dir)

        if not pid_path.is_file():
            raise FileNotFoundError(
                f"Uploaded P&ID not found: {pid_path}"
            )

        if io_path is None:
            raise FileNotFoundError(
                f"Uploaded IO list not found in: {upload_dir}"
            )

        if not MODEL_PATH.is_file():
            raise FileNotFoundError(
                f"M1 model weights not found: {MODEL_PATH}"
            )

        intermediate_dir.mkdir(parents=True, exist_ok=True)

        # Run detection, OCR, line detection, IO parsing, and associations.
        run_m1_pipeline(
            input_path=str(pid_path),
            output_dir=str(intermediate_dir),
            model_path=str(MODEL_PATH),
        )

        # Verify all required outputs exist and contain valid JSON.
        missing = [
            filename
            for filename in REQUIRED_OUTPUTS
            if not validate_json_file(intermediate_dir / filename)
        ]

        if missing:
            raise RuntimeError(
                "M1 did not generate valid required outputs: "
                + ", ".join(missing)
            )

        metadata = {
            "job_id": job_id,
            "pid_file": str(pid_path),
            "io_file": str(io_path),
            "intermediate_dir": str(intermediate_dir),
            "model_file": str(MODEL_PATH),
            "status": "completed",
            "outputs": list(REQUIRED_OUTPUTS),
        }

        metadata_path = intermediate_dir / "m1_input.json"

        with metadata_path.open("w", encoding="utf-8") as file:
            json.dump(metadata, file, indent=2)

        return metadata


m1_service = M1Service()
