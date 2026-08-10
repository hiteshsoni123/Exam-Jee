"""Ingestion pipeline — orchestrates:
render → extract → classify → solve → options → validate → persist.

Runs in a background thread (MVP); swap for RQ/Celery later without
changing stage logic.
"""
from __future__ import annotations
import logging
import traceback
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from ..ai.ai_service import AIService
from ..config import settings
from ..db import SessionLocal
from ..models import IngestionJob, Question, Upload
from ..validation.math_validator import (check_options, confidence_score,
                                         equivalent)
from .processors import render_pages

log = logging.getLogger("pipeline")


def run_job(job_id: str, file_bytes: bytes) -> None:
    db: Session = SessionLocal()
    try:
        job = db.get(IngestionJob, job_id)
        upload = db.get(Upload, job.upload_id)
        job.status = "processing"
        job.started_at = datetime.now(timezone.utc)
        db.commit()

        ai = AIService()
        pages = render_pages(file_bytes, upload.filename, upload.id)
        upload.page_count = len(pages)
        db.commit()

        total_saved, failures = 0, 0
        last_error: str | None = None
        for page in pages:
            job.progress = {"page": page["page_no"], "total_pages": len(pages),
                            "stage": "extracting", "saved": total_saved}
            db.commit()
            try:
                extracted = ai.extract_questions(page["image_bytes"],
                                                 ocr_hint=page["text_hint"])
            except Exception as e:
                log.exception("extract failed page %s", page["page_no"])
                last_error = f"Page {page['page_no']} extraction failed: {e}"
                failures += 1
                continue

            for raw in extracted:
                try:
                    q = process_question(ai, raw, upload, page)
                    db.add(q)
                    db.commit()
                    total_saved += 1
                    job.extracted_count = total_saved
                    job.progress = {**job.progress, "saved": total_saved,
                                    "stage": "processing questions"}
                    db.commit()
                except Exception as e:
                    db.rollback()
                    log.exception("question failed")
                    last_error = f"Question processing failed: {e}"
                    failures += 1

        job.status = "completed" if failures == 0 else ("partial" if total_saved else "failed")
        if total_saved == 0 and failures == 0:
            job.status = "failed"
            job.error = ("AI could not detect any question in the image. "
                         "Try a clearer, higher-resolution photo (crop to the "
                         "question, good lighting, straight angle). Backend "
                         "terminal has the raw model output for debugging.")
        if job.status != "completed" and last_error:
            job.error = last_error[:800]
        job.finished_at = datetime.now(timezone.utc)
        job.progress = {**(job.progress or {}), "stage": "done", "failures": failures}
        db.commit()
    except Exception as e:
        db.rollback()
        job = db.get(IngestionJob, job_id)
        if job:
            job.status = "failed"
            job.error = f"{e}\n{traceback.format_exc()[-1500:]}"
            job.finished_at = datetime.now(timezone.utc)
            db.commit()
    finally:
        db.close()


def process_question(ai: AIService, raw: dict, upload: Upload, page: dict) -> Question:
    original_text = (raw.get("original_text") or "").strip()
    if not original_text:
        raise ValueError("empty question text")
    extraction_ok = len(original_text) > 15 and not original_text.endswith(("...", "…"))

    cls = ai.classify(original_text)
    options = raw.get("options") or None
    printed_answer = raw.get("printed_answer")
    options_source = "extracted" if options else "ai_generated"

    # ---- solve (primary model) -------------------------------------------
    solved = ai.solve(original_text, options)

    # ---- self-consistency: re-solve and compare --------------------------
    agreement = None
    if settings.self_consistency_k > 0:
        agree, runs = 0, 0
        for _ in range(settings.self_consistency_k):
            try:
                second = ai.solve(original_text, options,
                                  model=settings.verifier_model)
                runs += 1
                same = False
                if options and second.get("answer_key") and solved.get("answer_key"):
                    same = second["answer_key"] == solved["answer_key"]
                else:
                    eq = equivalent(str(second.get("answer_value") or second.get("final_expression")),
                                    str(solved.get("answer_value") or solved.get("final_expression")))
                    same = eq is True
                agree += 1 if same else 0
            except Exception:
                continue
        agreement = agree / runs if runs else None

    # ---- options: extracted or generated ----------------------------------
    answer_source = "extracted" if printed_answer else "ai_generated"
    expected = solved.get("answer_value") or solved.get("final_expression")

    if options:
        if printed_answer and str(printed_answer).strip().upper()[:1] in "ABCD":
            correct = {"keys": [str(printed_answer).strip().upper()[:1]]}
        elif solved.get("answer_key"):
            correct = {"keys": [str(solved["answer_key"]).strip().upper()[:1]]}
        else:
            correct = {"keys": ["A"]}
        question_type = cls["question_type"]
    else:
        gen = ai.generate_options(original_text, solved)
        options = gen.get("options") or []
        correct = {"keys": [str(gen.get("correct_key", "A")).upper()[:1]]}
        question_type = "single_correct"  # converted to MCQ per requirement

    # ---- deterministic validation -----------------------------------------
    opt_notes = check_options(options, correct["keys"][0], str(expected) if expected else None)
    sympy_check = opt_notes.get("answer_matches")
    conf, status = confidence_score(
        printed_answer=bool(printed_answer),
        sympy_check=sympy_check,
        agreement=agreement,
        option_notes=opt_notes,
        extraction_ok=extraction_ok,
    )

    explanation = ai.generate_explanation(original_text, options, correct)

    return Question(
        owner_id=upload.user_id,
        upload_id=upload.id,
        source_page=page["page_no"],
        source_image_path=page["image_path"],
        original_text=original_text,
        question_text=original_text,
        question_type=question_type,
        options=options,
        correct_answer=correct,
        explanation=explanation,
        subject=cls["subject"],
        chapter=cls["chapter"],
        topic=cls.get("topic"),
        difficulty=cls["difficulty"],
        options_source=options_source,
        answer_source=answer_source,
        ai_generated=(options_source == "ai_generated" or answer_source == "ai_generated"),
        ai_confidence=conf,
        validation_status=status,
        validation_notes={"option_checks": opt_notes, "agreement": agreement,
                          "sympy_answer_match": sympy_check,
                          "extraction_ok": extraction_ok,
                          "solver_working": (solved.get("working") or "")[:2000]},
        model_used=f"{ai.provider.name}:{settings.vision_model}+{settings.text_model}",
    )
