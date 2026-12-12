from __future__ import annotations

import json
from pathlib import Path

import easyocr


SUPPORTED_IMAGE_EXTENSIONS = {
    ".png",
    ".jpg",
    ".jpeg",
    ".webp",
}


_reader = None


def _get_reader():
    """
    Create the EasyOCR reader once and reuse it.

    CPU mode is used because the current environment
    does not have a confirmed NVIDIA CUDA setup.
    """

    global _reader

    if _reader is None:
        print("Initializing EasyOCR...")

        _reader = easyocr.Reader(
            ["en"],
            gpu=False,
            verbose=True,
        )

    return _reader


def _read_image(
    image_path: str,
    page: int,
) -> list[dict]:
    """
    Run OCR on one P&ID page.
    """

    image_path = Path(image_path)

    if not image_path.exists():
        raise FileNotFoundError(
            f"OCR image not found: {image_path}"
        )

    if image_path.suffix.lower() not in SUPPORTED_IMAGE_EXTENSIONS:
        raise ValueError(
            f"Unsupported OCR image format: {image_path}"
        )

    reader = _get_reader()

    print(
        f"Running EasyOCR on page {page}: "
        f"{image_path.name}"
    )

    results = reader.readtext(
        str(image_path),
        detail=1,
        paragraph=False,
    )

    entries = []

    for result in results:
        if len(result) != 3:
            continue

        bbox, text, confidence = result

        text = str(text).strip()

        if not text:
            continue

        try:
            confidence = float(confidence)
        except (TypeError, ValueError):
            confidence = 0.0

        points = []

        for point in bbox:
            if len(point) >= 2:
                points.append(
                    [
                        round(float(point[0])),
                        round(float(point[1])),
                    ]
                )

        if len(points) != 4:
            continue

        x_values = [point[0] for point in points]
        y_values = [point[1] for point in points]

        entries.append(
            {
                "id": f"OCR-TEMP-{len(entries) + 1:04d}",
                "text": text,
                "confidence": round(confidence, 3),
                "bbox": [
                    min(x_values),
                    min(y_values),
                    max(x_values),
                    max(y_values),
                ],
                "page": page,
            }
        )

    return entries


def run_ocr_on_pages(
    pages_dir: str,
    output_path: str,
) -> list[dict]:
    """
    Run EasyOCR on every page image in a directory.

    Returns a flat list of OCR entries.
    """

    pages_dir = Path(pages_dir)
    output_path = Path(output_path)

    if not pages_dir.exists():
        raise FileNotFoundError(
            f"Pages directory not found: {pages_dir}"
        )

    image_paths = sorted(
        path
        for path in pages_dir.iterdir()
        if path.is_file()
        and path.suffix.lower()
        in SUPPORTED_IMAGE_EXTENSIONS
        and path.name.startswith("page_")
    )

    if not image_paths:
        raise ValueError(
            f"No page images found in: {pages_dir}"
        )

    all_ocr = []

    for page_number, image_path in enumerate(
        image_paths,
        start=1,
    ):
        page_entries = _read_image(
            str(image_path),
            page_number,
        )

        # Make OCR IDs globally unique across pages.
        for index, entry in enumerate(
             page_entries,
             start=len(all_ocr) + 1,
        ):
             entry["id"] = f"OCR-{index:04d}"

        all_ocr.extend(page_entries)

        print(
            f"Page {page_number}: "
            f"{len(page_entries)} OCR entries"
        )

    output_path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    with output_path.open(
        "w",
        encoding="utf-8",
    ) as file:
        json.dump(
            all_ocr,
            file,
            indent=2,
            ensure_ascii=False,
        )

    print(
        f"OCR output saved: {output_path}"
    )

    print(
        f"Total OCR entries: {len(all_ocr)}"
    )

    return all_ocr