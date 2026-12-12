from api.services.pipeline_service import PipelineService


def test_resolve_input_prefers_primary(tmp_path):
    primary = tmp_path / "primary.json"
    fallback = tmp_path / "fallback.json"
    primary.write_text("primary", encoding="utf-8")
    fallback.write_text("fallback", encoding="utf-8")
    assert PipelineService._resolve_input(primary, fallback) == primary


def test_resolve_input_uses_fallback(tmp_path):
    primary = tmp_path / "missing.json"
    fallback = tmp_path / "fallback.json"
    fallback.write_text("fallback", encoding="utf-8")
    assert PipelineService._resolve_input(primary, fallback) == fallback
