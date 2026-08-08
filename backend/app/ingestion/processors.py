"""PDF/Image processing — PyMuPDF page rendering + original preservation.

PyMuPDF is imported lazily/optionally: on some systems (e.g. brand-new Python
versions on Windows) its DLL fails to load. In that case the backend still
starts — images are processed via Pillow, and only PDF uploads report a clear
error telling the user how to fix PyMuPDF.
"""
from __future__ import annotations
import hashlib
import io
from pathlib import Path

from ..config import settings

try:
    import pymupdf
    HAVE_PYMUPDF = True
    PYMUPDF_ERROR = ""
except Exception as _e:  # ImportError or DLL load failure
    pymupdf = None
    HAVE_PYMUPDF = False
    PYMUPDF_ERROR = str(_e)

IMAGE_EXT = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tiff"}

PDF_HELP = (
    "PDF support unavailable (PyMuPDF failed to load: {err}). Fixes: "
    "1) install Microsoft Visual C++ Redistributable: https://aka.ms/vs/17/release/vc_redist.x64.exe  "
    "2) or use Python 3.12: py -3.12 -m venv .venv && pip install -r requirements.txt  "
    "3) or re-install: pip install --force-reinstall pymupdf. "
    "Image uploads (PNG/JPG) work without PyMuPDF."
)


def save_original(data: bytes, filename: str, upload_id: str) -> tuple[Path, str]:
    ext = Path(filename).suffix.lower() or ".bin"
    path = settings.storage_dir / "originals" / f"{upload_id}{ext}"
    path.write_bytes(data)
    return path, hashlib.sha256(data).hexdigest()


def _image_to_png(data: bytes) -> bytes:
    """Normalize any image to PNG using Pillow (no PyMuPDF needed)."""
    from PIL import Image
    img = Image.open(io.BytesIO(data))
    if img.mode not in ("RGB", "L"):
        img = img.convert("RGB")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def render_pages(data: bytes, filename: str, upload_id: str) -> list[dict]:
    """Return [{page_no, image_path, image_bytes, text_hint}] for a PDF or image."""
    ext = Path(filename).suffix.lower()
    pages_dir = settings.storage_dir / "pages"
    out: list[dict] = []

    if ext == ".pdf":
        if not HAVE_PYMUPDF:
            raise RuntimeError(PDF_HELP.format(err=PYMUPDF_ERROR[:120]))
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
        png = None
        if HAVE_PYMUPDF:
            try:
                doc = pymupdf.open(stream=data, filetype=ext.lstrip("."))
                pix = doc[0].get_pixmap(dpi=200)
                png = pix.tobytes("png")
            except Exception:
                png = None
        if png is None:
            try:
                png = _image_to_png(data)
            except Exception:
                png = data  # last resort: store as-is
        p.write_bytes(png)
        out.append({"page_no": 1, "image_path": str(p), "image_bytes": png,
                    "text_hint": ""})
    else:
        raise ValueError(f"Unsupported file type: {ext}")
    return out
