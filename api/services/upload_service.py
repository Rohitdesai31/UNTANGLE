from __future__ import annotations

from pathlib import Path

import pandas as pd
import pymupdf
from fastapi import UploadFile

from api.services.validation_service import validate_job_id
from shared.schemas import Job


PROJECT_ROOT = Path(__file__).resolve().parents[2]
BASE_UPLOAD_DIR = PROJECT_ROOT / "data" / "uploads"

ALLOWED_PID_EXTENSIONS = {".pdf"}
ALLOWED_IO_EXTENSIONS = {".xlsx", ".xls"}

MAX_PID_SIZE = 50 * 1024 * 1024       # 50 MB
MAX_IO_SIZE = 10 * 1024 * 1024        # 10 MB


class UploadService:
    """Handles validation and storage of UNTANGLE input files."""

    @staticmethod
    def _validate_extension(
        filename: str | None,
        allowed_extensions: set[str],
        file_description: str,
    ) -> str:
        if not filename:
            raise ValueError(f"{file_description} filename is required.")

        extension = Path(filename).suffix.lower()

        if extension not in allowed_extensions:
            allowed = ", ".join(sorted(allowed_extensions))
            raise ValueError(
                f"Invalid {file_description} file type. "
                f"Allowed extensions: {allowed}"
            )

        return extension

    @staticmethod
    def _validate_pdf_file(pdf_path: Path) -> None:
        if not pdf_path.is_file() or pdf_path.stat().st_size == 0:
            raise ValueError("Uploaded P&ID PDF file is empty.")

        with pdf_path.open("rb") as file:
            header = file.read(5)
        if not header.startswith(b"%PDF-"):
            raise ValueError("Uploaded P&ID file is not a valid PDF document.")

        document = None
        try:
            document = pymupdf.open(pdf_path)
            if document.needs_pass:
                raise ValueError(
                    "Uploaded P&ID PDF is password-protected and cannot be processed."
                )
            if len(document) == 0:
                raise ValueError("Uploaded P&ID PDF contains no pages.")
        except ValueError:
            raise
        except Exception as exc:
            raise ValueError(f"Uploaded P&ID PDF is corrupted or unreadable: {exc}") from exc
        finally:
            if document is not None:
                document.close()

    @staticmethod
    def _validate_io_file(io_path: Path) -> None:
        if not io_path.is_file() or io_path.stat().st_size == 0:
            raise ValueError("Uploaded IO list Excel file is empty.")

        try:
            df = pd.read_excel(io_path)
        except Exception as exc:
            raise ValueError(
                f"Uploaded IO list Excel file is invalid or unreadable: {exc}"
            ) from exc

        if df.empty and len(df.columns) == 0:
            raise ValueError("Uploaded IO list Excel file contains no columns or rows.")

    @staticmethod
    async def _save_file(
        upload_file: UploadFile,
        destination: Path,
        max_size: int,
    ) -> int:
        total_size = 0

        destination.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        try:
            with destination.open("wb") as output:
                while True:
                    chunk = await upload_file.read(1024 * 1024)

                    if not chunk:
                        break

                    total_size += len(chunk)

                    if total_size > max_size:
                        raise ValueError(
                            f"File '{upload_file.filename}' exceeds "
                            f"the maximum allowed size."
                        )

                    output.write(chunk)

        finally:
            await upload_file.close()

        return total_size

    async def save_job_files(
        self,
        job: Job,
        pid_file: UploadFile,
        io_file: UploadFile,
    ) -> dict:
        validate_job_id(job.id)

        self._validate_extension(
            pid_file.filename,
            ALLOWED_PID_EXTENSIONS,
            "P&ID",
        )

        io_ext = self._validate_extension(
            io_file.filename,
            ALLOWED_IO_EXTENSIONS,
            "IO list",
        )

        job_directory = BASE_UPLOAD_DIR / job.id
        job_directory.mkdir(
            parents=True,
            exist_ok=True,
        )

        pid_path = job_directory / "pid.pdf"
        io_path = job_directory / f"io_list{io_ext}"

        # Clean up opposite extension if re-uploading to same job
        other_io = job_directory / ("io_list.xls" if io_ext == ".xlsx" else "io_list.xlsx")
        if other_io.exists():
            other_io.unlink()

        pid_size = await self._save_file(
            pid_file,
            pid_path,
            MAX_PID_SIZE,
        )

        try:
            self._validate_pdf_file(pid_path)
            io_size = await self._save_file(
                io_file,
                io_path,
                MAX_IO_SIZE,
            )
            self._validate_io_file(io_path)
        except Exception:
            if pid_path.exists():
                pid_path.unlink()
            if io_path.exists():
                io_path.unlink()
            raise

        return {
            "job_id": job.id,
            "pid_file": {
                "filename": Path(pid_file.filename or "pid.pdf").name,
                "path": str(pid_path),
                "size": pid_size,
            },
            "io_file": {
                "filename": Path(io_file.filename or f"io_list{io_ext}").name,
                "path": str(io_path),
                "size": io_size,
            },
        }


upload_service = UploadService()
