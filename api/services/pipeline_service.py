from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from api.services.job_service import job_service
from api.services.m1_contract_service import m1_contract_service
from api.services.m1_output_service import m1_output_service
from api.services.m1_service import m1_service
from api.services.validation_service import (
    REQUIRED_OUTPUT_FILES,
    find_missing_files,
    validate_job_id,
    validate_json_file,
)

from m2_topology.graph_builder import build_graph_from_files
from m2_topology.topology_validator import validate_topology

from m3_simplify.audit import create_audit
from m3_simplify.layout import calculate_layout
from m3_simplify.preservation import apply_preservation_rules
from m3_simplify.routing import route_edges
from m3_simplify.simplify import simplify_graph
from m3_simplify.svg_generator import create_mapping, generate_svg


PROJECT_ROOT = Path(__file__).resolve().parents[2]
BASE_OUTPUT_DIR = PROJECT_ROOT / "data" / "outputs"
BASE_INTERMEDIATE_DIR = PROJECT_ROOT / "data" / "intermediate"
BASE_UPLOAD_DIR = PROJECT_ROOT / "data" / "uploads"
FIXTURE_DIR = PROJECT_ROOT / "fixtures"


class PipelineStageError(RuntimeError):
    """Exception annotated with the pipeline stage that failed."""

    def __init__(self, stage: str, message: str) -> None:
        super().__init__(message)
        self.stage = stage
        self.message = message


class PipelineService:
    """
    Orchestrate M1 detection, M2 topology validation,
    M3 simplification, SVG generation, mapping and audit.

    Unresolved process connections are retained as validation
    findings. They are not silently converted into graph edges.
    Other topology validation errors remain blocking.
    """

    @staticmethod
    def _write_json(path: Path, data: Any) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)

        with path.open("w", encoding="utf-8") as file:
            json.dump(data, file, indent=2, ensure_ascii=False)

    @staticmethod
    def _get_validation_errors(validation: dict) -> list:
        errors = validation.get("errors", [])

        if errors is None:
            return []

        if not isinstance(errors, list):
            raise ValueError(
                "Invalid topology validator response: "
                "'errors' must be a list."
            )

        return errors

    @staticmethod
    def _is_unresolved_connection(error: Any) -> bool:
        return (
            isinstance(error, dict)
            and error.get("reason")
            == "unresolved_process_connection"
        )

    @staticmethod
    def _find_uploaded_io(upload_dir: Path) -> Path | None:
        for name in ("io_list.xlsx", "io_list.xls"):
            candidate = upload_dir / name
            if candidate.is_file():
                return candidate
        return None

    def process_job(self, job_id: str) -> dict:
        validate_job_id(job_id)

        output_dir = BASE_OUTPUT_DIR / job_id
        output_dir.mkdir(parents=True, exist_ok=True)

        input_dir = BASE_INTERMEDIATE_DIR / job_id
        input_dir.mkdir(parents=True, exist_ok=True)

        upload_dir = BASE_UPLOAD_DIR / job_id
        pid_path = upload_dir / "pid.pdf"
        io_path = self._find_uploaded_io(upload_dir)

        has_any_upload = pid_path.exists() or io_path is not None

        # -----------------------------------------------------
        # M1 — Prepare uploaded P&ID and IO list
        # -----------------------------------------------------
        if has_any_upload:
            if not pid_path.is_file():
                raise PipelineStageError(
                    "input",
                    f"Uploaded P&ID PDF is missing for job '{job_id}'.",
                )
            if io_path is None:
                raise PipelineStageError(
                    "input",
                    f"Uploaded IO list Excel file is missing for job '{job_id}'.",
                )

            job_service.update_status(
                job_id,
                "processing",
                "Running M1 symbol detection, OCR, and line extraction.",
                stage="vision",
            )

            try:
                m1_service.prepare_job(job_id)
            except Exception as exc:
                raise PipelineStageError("vision", str(exc)) from exc

            # Ensure mandatory OCR output was also produced for real PDFs.
            if not validate_json_file(input_dir / "ocr.json"):
                raise PipelineStageError(
                    "ocr",
                    "M1 failed to generate valid ocr.json.",
                )

        # -----------------------------------------------------
        # M1 → M2 — Validate the M1 output contract
        # -----------------------------------------------------
        if not m1_output_service.outputs_available(job_id):
            missing = m1_output_service.get_missing_outputs(job_id)
            raise PipelineStageError(
                "vision",
                "M1 outputs are missing; cannot complete processing without detections: "
                + ", ".join(missing),
            )

        contract = m1_contract_service.validate_job_outputs(job_id)
        if not contract.get("ready", False):
            missing = contract.get("missing_files", [])
            raise PipelineStageError(
                "vision",
                "M1 outputs are not ready: " + ", ".join(missing),
            )

        m1_outputs = m1_output_service.get_output_paths_if_ready(job_id)

        symbols_path = m1_outputs["symbols"]
        lines_path = m1_outputs["lines"]
        associations_path = m1_outputs["associations"]
        io_list_path = m1_outputs["io_list"]
        input_source = "m1"

        # -----------------------------------------------------
        # M2 — Build and validate the topology graph
        # -----------------------------------------------------
        job_service.update_status(
            job_id,
            "processing",
            "Constructing and validating process topology graph.",
            stage="topology",
        )

        try:
            graph = build_graph_from_files(
                symbols_path=str(symbols_path),
                lines_path=str(lines_path),
                associations_path=str(associations_path),
                io_list_path=str(io_list_path),
                output_path=str(output_dir / "graph.json"),
            )
            validation = validate_topology(graph)
        except Exception as exc:
            raise PipelineStageError("topology", str(exc)) from exc

        validation_errors = self._get_validation_errors(validation)

        unresolved_errors = [
            error
            for error in validation_errors
            if self._is_unresolved_connection(error)
        ]

        blocking_errors = [
            error
            for error in validation_errors
            if not self._is_unresolved_connection(error)
        ]

        validation_report = {
            **validation,
            "job_id": job_id,
            "input_source": input_source,
            "blocking_errors": blocking_errors,
            "unresolved_connections": unresolved_errors,
            "partial_output": bool(unresolved_errors),
        }

        self._write_json(
            output_dir / "validation.json",
            validation_report,
        )

        if blocking_errors:
            raise PipelineStageError(
                "topology",
                f"Topology validation failed: {blocking_errors}",
            )

        if not validation.get("valid", False) and not validation_errors:
            raise PipelineStageError(
                "topology",
                "Topology validation failed without providing diagnostic errors.",
            )

        # -----------------------------------------------------
        # M3 — Simplification, layout, edge routing & SVG
        # -----------------------------------------------------
        job_service.update_status(
            job_id,
            "processing",
            "Generating simplified process sketch and traceability mapping.",
            stage="simplification",
        )

        try:
            preserved_graph = apply_preservation_rules(graph)
            simple_graph = simplify_graph(preserved_graph)
            simple_graph = calculate_layout(simple_graph)
            simple_graph = route_edges(simple_graph)

            simple_graph_path = output_dir / "graph_simple.json"
            self._write_json(simple_graph_path, simple_graph)

            sketch_path = output_dir / "sketch.svg"
            generate_svg(simple_graph, str(sketch_path))

            mapping = create_mapping(simple_graph)
            mapping_path = output_dir / "mapping.json"
            self._write_json(mapping_path, mapping)
        except Exception as exc:
            raise PipelineStageError("simplification", str(exc)) from exc

        # -----------------------------------------------------
        # M3 — Create audit and verify all outputs
        # -----------------------------------------------------
        job_service.update_status(
            job_id,
            "processing",
            "Running engineering audit and validating outputs.",
            stage="validation",
        )

        try:
            graph["validation"] = validation_report
            audit = create_audit(graph, simple_graph)

            audit["topology_validation"] = validation_report
            audit["unresolved_process_connections"] = unresolved_errors
            audit["partial_output"] = bool(unresolved_errors)
            if (
                not validation.get("valid", False)
                or bool(unresolved_errors)
                or bool(blocking_errors)
            ):
                audit["overall"] = "FAIL"
                audit["status"] = "FAIL"

            audit_path = output_dir / "audit.json"
            self._write_json(audit_path, audit)
        except Exception as exc:
            raise PipelineStageError("validation", str(exc)) from exc

        missing_outputs = find_missing_files(output_dir, REQUIRED_OUTPUT_FILES)
        if missing_outputs:
            raise PipelineStageError(
                "validation",
                "Missing mandatory output files after processing: "
                + ", ".join(missing_outputs),
            )

        # -----------------------------------------------------
        # Final response
        # -----------------------------------------------------
        return {
            "job_id": job_id,
            "status": "completed",
            "outputs": {
                "graph": str(output_dir / "graph.json"),
                "graph_simple": str(simple_graph_path),
                "mapping": str(mapping_path),
                "sketch": str(sketch_path),
                "audit": str(audit_path),
                "validation": str(output_dir / "validation.json"),
            },
            "summary": {
                "graph_nodes": len(graph.get("nodes", [])),
                "graph_edges": len(graph.get("edges", [])),
                "simplified_nodes": len(simple_graph.get("nodes", [])),
                "simplified_edges": len(simple_graph.get("edges", [])),
                "mapping_count": len(mapping.get("nodes", {})),
                "io_coverage": audit.get(
                    "io_coverage_percent",
                    audit.get("io_coverage", 0.0),
                ),
                "status": audit.get("overall", audit.get("status", "FAIL")),
                "topology_valid": validation.get("valid", False),
                "unresolved_process_connections": len(unresolved_errors),
                "partial_output": bool(unresolved_errors),
            },
        }

    @staticmethod
    def _resolve_input(
        primary: Path,
        fallback: Path,
    ) -> Path:
        """Prefer job-specific inputs; use fixtures only as fallback."""
        if primary.exists():
            return primary

        if fallback.exists():
            return fallback

        raise FileNotFoundError(
            "Required pipeline input not found: "
            f"{primary} or {fallback}"
        )


pipeline_service = PipelineService()
