import os
import re
import uuid
from pathlib import Path
from pypdf import PdfReader

ALLOWED_EXTENSIONS = {"pdf"}
MAX_FILE_SIZE_BYTES = 10 * 1024 * 1024  # 10 MB
MAX_EXTRACTED_CHARS = 12000
MAX_EXTRACTED_FIGURES = 8
MIN_IMAGE_BYTES = 1024

BASE_DIR = Path(__file__).resolve().parent
FIGURES_DIR = BASE_DIR / "static" / "figures"


def allowed_file(filename: str) -> bool:
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


def _detect_image_extension(data: bytes) -> str | None:
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return ".png"
    if data.startswith(b"\xff\xd8\xff"):
        return ".jpg"
    if data.startswith((b"GIF87a", b"GIF89a")):
        return ".gif"
    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return ".webp"
    return None


def extract_text_from_pdf(file_path: str, max_chars: int = MAX_EXTRACTED_CHARS) -> dict:
    """
    Validate PDF size, extract clean text per page, and extract embedded figures.
    Returns: {"text", "page_count", "truncated", "figures", "pages"}.
    """
    if not os.path.exists(file_path):
        raise FileNotFoundError("Uploaded PDF file could not be found.")

    file_size = os.path.getsize(file_path)
    if file_size == 0:
        raise ValueError("The uploaded PDF file is empty.")
    if file_size > MAX_FILE_SIZE_BYTES:
        raise ValueError("PDF file exceeds the 10 MB size limit.")

    try:
        reader = PdfReader(file_path)
    except Exception as exc:
        raise ValueError(f"Could not read PDF file: {exc}") from exc

    page_count = len(reader.pages)
    if page_count == 0:
        raise ValueError("The uploaded PDF has no pages.")

    FIGURES_DIR.mkdir(parents=True, exist_ok=True)
    batch_id = uuid.uuid4().hex[:10]

    extracted_parts = []
    pages_info = []
    figures = []

    for page_num, page in enumerate(reader.pages, start=1):
        page_text = (page.extract_text() or "").strip()
        if page_text:
            extracted_parts.append(page_text)
            pages_info.append({"page": page_num, "text": page_text})

        if len(figures) < MAX_EXTRACTED_FIGURES:
            try:
                page_images = getattr(page, "images", [])
                for img_idx, img in enumerate(page_images, start=1):
                    if len(figures) >= MAX_EXTRACTED_FIGURES:
                        break
                    img_data = getattr(img, "data", b"") or b""
                    if len(img_data) < MIN_IMAGE_BYTES:
                        continue
                    ext = _detect_image_extension(img_data)
                    if not ext:
                        continue
                    filename = f"pdf_{batch_id}_p{page_num}_{img_idx}{ext}"
                    out_path = FIGURES_DIR / filename
                    out_path.write_bytes(img_data)
                    figures.append({
                        "page": page_num,
                        "figure_path": f"figures/{filename}",
                        "label": f"Figure {len(figures) + 1} (Page {page_num})",
                    })
            except Exception:
                # Some compressed PDF streams require optional image codecs; skip gracefully
                pass

    raw_text = "\n\n".join(extracted_parts)
    cleaned_text = re.sub(r"[ \t]+", " ", raw_text)
    cleaned_text = re.sub(r"\n{3,}", "\n\n", cleaned_text).strip()

    if len(cleaned_text) < 40:
        raise ValueError(
            "Not enough readable text was found in this PDF. "
            "Scanned or image-only PDFs require OCR before generating a quiz."
        )

    truncated = len(cleaned_text) > max_chars
    final_text = cleaned_text[:max_chars].strip() if truncated else cleaned_text

    return {
        "text": final_text,
        "page_count": page_count,
        "truncated": truncated,
        "figures": figures,
        "pages": pages_info,
    }
