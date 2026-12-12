import pytest
from m1_vision import ocr


def test_missing_image_raises_error(tmp_path):
    with pytest.raises(FileNotFoundError):
        ocr._read_image(str(tmp_path / "missing.png"), 1)
