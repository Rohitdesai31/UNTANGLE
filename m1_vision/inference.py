from __future__ import annotations

import json
from pathlib import Path

from PIL import Image

from m1_vision.pdf_processor import pdf_to_images
from m1_vision.preprocess import validate_image
from m1_vision.detector import detect_symbols
from m1_vision.ocr import run_ocr_on_pages
from m1_vision.association import associate_tags
from m1_vision.line_detector import (
    detect_lines,
    filter_line_candidates,
    merge_line_segments,
    associate_lines_with_symbols,
    associate_lines_with_lines,
    classify_line_types,
)
from m1_vision.io_parser import parse_io_excel


SUPPORTED_IMAGE_EXTENSIONS = {
    ".png",
    ".jpg",
    ".jpeg",
    ".webp",
}


def _prepare_input(
    input_path: Path,
    output_dir: Path,
):
    """
    Normalize PDF or image input into page images.
    """

    suffix = input_path.suffix.lower()

    if suffix == ".pdf":
        print("Input type: PDF")
        print("Converting PDF into page images...")

        pages_data = pdf_to_images(
            str(input_path),
            str(output_dir),
        )

        return pages_data

    if suffix in SUPPORTED_IMAGE_EXTENSIONS:
        print("Input type: Image")
        print("Validating image...")

        validate_image(str(input_path))

        output_image = output_dir / "page_1.png"

        with Image.open(input_path) as image:
            image = image.convert("RGB")
            image.save(output_image)

            width, height = image.size

        pages_data = [
            {
                "id": "PAGE-001",
                "page_number": 1,
                "width": width,
                "height": height,
            }
        ]

        with open(
            output_dir / "pages.json",
            "w",
            encoding="utf-8",
        ) as file:
            json.dump(
                pages_data,
                file,
                indent=2,
            )

        return pages_data

    raise ValueError(
        "Unsupported input format. "
        "Use a PDF or PNG/JPG/JPEG/WEBP image."
    )


def run_m1_pipeline(
    input_path: str,
    output_dir: str,
    model_path: str,
):
    """
    Run the complete M1 vision pipeline.

    Outputs:
        pages.json
        symbols.json
        ocr.json
        lines.json
        associations.json
        io_list.json
    """

    input_path = Path(input_path)
    output_dir = Path(output_dir)
    model_path = Path(model_path)

    if not input_path.exists():
        raise FileNotFoundError(
            f"Input file not found: {input_path}"
        )

    if not model_path.exists():
        raise FileNotFoundError(
            f"Model not found: {model_path}"
        )

    output_dir.mkdir(
        parents=True,
        exist_ok=True,
    )

    # --------------------------------------------------
    # 1. Normalize input into page images
    # --------------------------------------------------

    pages_data = _prepare_input(
        input_path,
        output_dir,
    )

    # --------------------------------------------------
    # 2. Save page metadata
    # --------------------------------------------------

    pages_path = output_dir / "pages.json"

    with pages_path.open(
        "w",
        encoding="utf-8",
    ) as file:
        json.dump(
            pages_data,
            file,
            indent=2,
        )

    # --------------------------------------------------
    # 3. YOLO symbol detection
    # --------------------------------------------------

    all_symbols = []
    symbol_number = 1

    for page in pages_data:
        page_number = page["page_number"]

        image_path = (
            output_dir
            / f"page_{page_number}.png"
        )

        print(
            f"Detecting symbols on page "
            f"{page_number}..."
        )

        symbols = detect_symbols(
            str(image_path),
            str(model_path),
            page_number,
        )

        # Ensure globally unique symbol IDs.
        for symbol in symbols:
            symbol["id"] = (
                f"SYM-{symbol_number:03d}"
            )
            symbol_number += 1

        all_symbols.extend(symbols)

    # --------------------------------------------------
    # 4. EasyOCR
    # --------------------------------------------------

    print("\nRunning OCR...")

    ocr_path = output_dir / "ocr.json"

    all_ocr = run_ocr_on_pages(
        str(output_dir),
        str(ocr_path),
    )

    # --------------------------------------------------
    # 5. Parse IO Excel
    # --------------------------------------------------

    upload_io_path = None
    for candidate_name in ("io_list.xlsx", "io_list.xls"):
        candidate = input_path.parent / candidate_name
        if candidate.exists():
            upload_io_path = candidate
            break

    if upload_io_path is None:
        raise FileNotFoundError(
            "IO list Excel file not found beside "
            f"the input P&ID in: {input_path.parent}"
        )

    print("\nParsing IO list...")

    io_list_path = (
        output_dir / "io_list.json"
    )

    io_list = parse_io_excel(
        str(upload_io_path),
        str(io_list_path),
    )

    # --------------------------------------------------
    # 6. Associate OCR tags with symbols
    # --------------------------------------------------

    print(
        "\nAssociating OCR tags with symbols..."
    )

    all_symbols, associations = associate_tags(
        all_symbols,
        all_ocr,
        io_list=io_list,
    )

    # --------------------------------------------------
    # 7. Detect process lines
    # --------------------------------------------------

    print("\nDetecting process lines...")

    all_lines = []
    next_line_number = 1

    for page in pages_data:
        page_number = page["page_number"]

        image_path = (
            output_dir
            / f"page_{page_number}.png"
        )

        page_lines = detect_lines(
            str(image_path),
            page=page_number,
        )

        page_symbols = [
            symbol for symbol in all_symbols
            if symbol.get("page") == page_number
        ]

        page_ocr = [
            entry for entry in all_ocr
            if entry.get("page") == page_number
        ]

        # Remove short, diagonal, border, and symbol/text-interior candidates.
        with Image.open(image_path) as page_image:
            image_width, image_height = page_image.size

        page_lines = filter_line_candidates(
            page_lines,
            image_width,
            image_height,
            symbols=page_symbols,
            ocr_data=page_ocr,
        )

        # Merge fragmented horizontal and vertical segments.
        page_lines = merge_line_segments(page_lines)

        # Assign globally unique line IDs across all pages.
        for line in page_lines:
            line["id"] = f"LINE-{next_line_number:04d}"
            next_line_number += 1

        # Store cleaned lines and associate them with symbols and intersecting lines.
        all_lines.extend(page_lines)

        endpoint_associations = associate_lines_with_symbols(
            page_lines,
            page_symbols,
            max_distance=40,
        )
        associations.extend(endpoint_associations)

        line_associations = associate_lines_with_lines(
            page_lines,
            max_distance=15,
        )
        associations.extend(line_associations)

    # Classify conservatively from endpoint symbol evidence.
    all_lines = classify_line_types(
        all_lines, associations, all_symbols
    )

    lines_path = output_dir / "lines.json"

    with lines_path.open(
        "w",
        encoding="utf-8",
    ) as file:
        json.dump(
            all_lines,
            file,
            indent=2,
        )

    # --------------------------------------------------
    # 8. Save symbols
    # --------------------------------------------------

    symbols_path = output_dir / "symbols.json"

    with symbols_path.open(
        "w",
        encoding="utf-8",
    ) as file:
        json.dump(
            all_symbols,
            file,
            indent=2,
        )

    # --------------------------------------------------
    # 9. Save associations
    # --------------------------------------------------

    associations_path = (
        output_dir / "associations.json"
    )

    with associations_path.open(
        "w",
        encoding="utf-8",
    ) as file:
        json.dump(
            associations,
            file,
            indent=2,
        )

    # --------------------------------------------------
    # 10. Final summary
    # --------------------------------------------------

    print("\nM1 vision pipeline complete.")

    print(
        f"Pages processed: {len(pages_data)}"
    )

    print(
        f"Symbols detected: {len(all_symbols)}"
    )

    print(
        f"OCR entries: {len(all_ocr)}"
    )

    print(
        f"IO entries: {len(io_list)}"
    )

    print(
        "Line candidates: "
        f"{len(all_lines)} "
        f"(process: {sum(line.get('line_type') == 'process' for line in all_lines)}, "
        f"instrument: {sum(line.get('line_type') == 'instrument' for line in all_lines)}, "
        f"unknown: {sum(line.get('line_type') == 'unknown' for line in all_lines)})"
    )

    print(
        f"Associations: {len(associations)}"
    )

    print(
        f"Pages saved: {pages_path}"
    )

    print(
        f"Symbols saved: {symbols_path}"
    )

    print(
        f"OCR saved: {ocr_path}"
    )

    print(
        f"IO list saved: {io_list_path}"
    )

    print(
        f"Lines saved: {lines_path}"
    )

    print(
        f"Associations saved: {associations_path}"
    )

    return {
        "pages": pages_data,
        "symbols": all_symbols,
        "ocr": all_ocr,
        "io_list": io_list,
        "lines": all_lines,
        "associations": associations,
    }


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(
        description=(
            "Run the UNTANGLE M1 vision pipeline "
            "on a P&ID PDF or image."
        )
    )

    parser.add_argument(
        "--input",
        required=True,
        help=(
            "Path to the input P&ID PDF "
            "or image."
        ),
    )

    parser.add_argument(
        "--out",
        required=True,
        help=(
            "Directory where M1 outputs "
            "will be saved."
        ),
    )

    parser.add_argument(
        "--model",
        required=True,
        help="Path to the trained YOLO model.",
    )

    args = parser.parse_args()

    run_m1_pipeline(
        input_path=args.input,
        output_dir=args.out,
        model_path=args.model,
    )
