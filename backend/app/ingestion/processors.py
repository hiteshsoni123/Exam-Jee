"""PDF/Image processing — PyMuPDF page rendering + original preservation."""
from __future__ import annotations
import hashlib
from pathlib import Path
import pymupdf
from ..config import settings

IMAGE_EXT = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tiff"}


def save_original(data: bytes, filename: str, upload_id: str) -> tuple[Path, str]:
    ext = Path(filename).suffix.lower() or ".bin"
    path = settings.storage_dir / "originals" / f"{upload_id}{ext}"
    path.write_bytes(data)
    return path, hashlib.sha256(data).hexdigest()


def render_pages(data: bytes, filename: str, upload_id: str) -> list[dict]:
    """Return [{page_no, image_path, image_bytes, text_hint}] for a PDF or image."""
    ext = Path(filename).suffix.lower()
    pages_dir = settings.storage_dir / "pages"
    out: list[dict] = []
    if ext == ".pdf":
        doc = pymupdf.open(stream=data, filetype="pdf")
        for i, page in enumerate(doc, start=1):
            pix = page.get_pixmap(dpi=200)
            png = pix.tobytes("png")
            p = pages_dir / f"{upload_id}_p{i}.png"
            p.write_bytes(png)
            out.append({"page_no": i, "image_path": str(p), "image_bytes": png,
                        "text_hint": page.get_text().strip()})
        doc.close()
    elif ext in IMAGE_EXT:
        p = pages_dir / f"{upload_id}_p1.png"
        # normalize to PNG via pymupdf (handles most formats)
        try:
            doc = pymupdf.open(stream=data, filetype=ext.lstrip("."))
            pix = doc[0].get_pixmap(dpi=200)
            png = pix.tobytes("png")
        except Exception:
            png = data
        p.write_bytes(png)
        out.append({"page_no": 1, "image_path": str(p), "image_bytes": png,
                    "text_hint": ""})
    else:
        raise ValueError(f"Unsupported file type: {ext}")
    return out
