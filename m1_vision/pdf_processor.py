from pathlib import Path
import json
import pymupdf


def pdf_to_images(pdf_path: str, output_dir: str):
    """Convert each PDF page into a PNG image and create pages.json."""

    pdf_file = Path(pdf_path)
    if not pdf_file.is_file() or pdf_file.stat().st_size == 0:
        raise ValueError(f"P&ID PDF file is missing or empty: {pdf_path}")

    pdf = None
    pages = []

    try:
        pdf = pymupdf.open(pdf_path)
        if pdf.needs_pass:
            raise ValueError(
                f"P&ID PDF is password-protected and cannot be processed: {pdf_path}"
            )
        if len(pdf) == 0:
            raise ValueError(f"P&ID PDF contains no pages: {pdf_path}")

        output_path = Path(output_dir)
        output_path.mkdir(parents=True, exist_ok=True)

        for page_number, page in enumerate(pdf):
            pix = page.get_pixmap(matrix=pymupdf.Matrix(2, 2), alpha=False)

            image_filename = f"page_{page_number + 1}.png"
            image_path = output_path / image_filename

            pix.save(image_path)

            pages.append({
                "id": f"PAGE-{page_number + 1:03d}",
                "page_number": page_number + 1,
                "width": pix.width,
                "height": pix.height,
            })
    except ValueError:
        raise
    except Exception as exc:
        raise ValueError(f"Failed to read P&ID PDF '{pdf_path}': {exc}") from exc
    finally:
        if pdf is not None:
            pdf.close()

    json_path = Path(output_dir) / "pages.json"

    with open(json_path, "w", encoding="utf-8") as file:
        json.dump(pages, file, indent=2)

    return pages
