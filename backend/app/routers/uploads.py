from __future__ import annotations
import threading
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from ..db import get_db
from ..ingestion.pipeline import run_job
from ..ingestion.processors import IMAGE_EXT, save_original
from ..models import IngestionJob, Upload, User
from .auth import current_user

router = APIRouter(prefix="/api/v1", tags=["uploads"])

MAX_SIZE = 25 * 1024 * 1024
ALLOWED = IMAGE_EXT | {".pdf"}


@router.post("/uploads")
async def upload_files(files: list[UploadFile] = File(...),
                       db: Session = Depends(get_db),
                       user: User = Depends(current_user)):
    results = []
    for f in files:
        ext = Path(f.filename or "x").suffix.lower()
        if ext not in ALLOWED:
            raise HTTPException(400, f"Unsupported file type: {ext}")
        data = await f.read()
        if len(data) > MAX_SIZE:
            raise HTTPException(400, f"{f.filename}: exceeds 25 MB limit")
        # magic-byte sanity
        if ext == ".pdf" and not data[:5] == b"%PDF-":
            raise HTTPException(400, f"{f.filename}: not a valid PDF")

        upload = Upload(user_id=user.id, filename=f.filename,
                        file_type="pdf" if ext == ".pdf" else "image",
                        storage_path="", sha256="")
        db.add(upload)
        db.flush()
        path, digest = save_original(data, f.filename, upload.id)
        upload.storage_path = str(path)
        upload.sha256 = digest

        job = IngestionJob(upload_id=upload.id, user_id=user.id)
        db.add(job)
        db.commit()

        threading.Thread(target=run_job, args=(job.id, data), daemon=True).start()
        results.append({"upload_id": upload.id, "job_id": job.id,
                        "filename": f.filename})
    return {"uploads": results}


@router.get("/jobs")
def list_jobs(db: Session = Depends(get_db), user: User = Depends(current_user)):
    jobs = (db.query(IngestionJob, Upload)
            .join(Upload, Upload.id == IngestionJob.upload_id)
            .filter(IngestionJob.user_id == user.id)
            .order_by(IngestionJob.started_at.desc().nullslast()).limit(30).all())
    return [{"job_id": j.id, "filename": u.filename, "status": j.status,
             "progress": j.progress, "extracted_count": j.extracted_count,
             "error": j.error} for j, u in jobs]


@router.get("/jobs/{job_id}")
def job_status(job_id: str, db: Session = Depends(get_db),
               user: User = Depends(current_user)):
    job = db.get(IngestionJob, job_id)
    if not job or job.user_id != user.id:
        raise HTTPException(404, "Job not found")
    return {"job_id": job.id, "status": job.status, "progress": job.progress,
            "extracted_count": job.extracted_count, "error": job.error}


@router.get("/pages/{upload_id}/{page_no}")
def page_image(upload_id: str, page_no: int, db: Session = Depends(get_db),
               user: User = Depends(current_user)):
    upload = db.get(Upload, upload_id)
    if not upload or upload.user_id != user.id:
        raise HTTPException(404, "Not found")
    from ..config import settings
    p = settings.storage_dir / "pages" / f"{upload_id}_p{page_no}.png"
    if not p.exists():
        raise HTTPException(404, "Page image not found")
    return FileResponse(p, media_type="image/png")
