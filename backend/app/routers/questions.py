from __future__ import annotations
import json
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import or_
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import Question, User
from .auth import current_user

router = APIRouter(prefix="/api/v1", tags=["questions"])

SYLLABUS = json.loads((Path(__file__).resolve().parent.parent / "data" /
                       "jee_syllabus.json").read_text())


def q_out(q: Question, include_answer: bool = True) -> dict:
    d = {
        "id": q.id, "question_text": q.question_text, "original_text": q.original_text,
        "question_type": q.question_type, "options": q.options,
        "subject": q.subject, "chapter": q.chapter, "topic": q.topic,
        "difficulty": q.difficulty, "options_source": q.options_source,
        "answer_source": q.answer_source, "ai_generated": q.ai_generated,
        "ai_confidence": q.ai_confidence, "validation_status": q.validation_status,
        "upload_id": q.upload_id, "source_page": q.source_page,
        "model_used": q.model_used,
        "created_at": q.created_at.isoformat() if q.created_at else None,
    }
    if include_answer:
        d["correct_answer"] = q.correct_answer
        d["explanation"] = q.explanation
        d["validation_notes"] = q.validation_notes
    return d


@router.get("/syllabus")
def syllabus():
    return SYLLABUS


@router.get("/questions")
def list_questions(subject: str | None = None, chapter: str | None = None,
                   difficulty: str | None = None, status: str | None = None,
                   qtype: str | None = None, q: str | None = None,
                   page: int = Query(1, ge=1), page_size: int = Query(20, le=100),
                   db: Session = Depends(get_db), user: User = Depends(current_user)):
    query = db.query(Question).filter(Question.owner_id == user.id)
    if subject:
        query = query.filter(Question.subject == subject)
    if chapter:
        query = query.filter(Question.chapter == chapter)
    if difficulty:
        query = query.filter(Question.difficulty == difficulty)
    if status:
        query = query.filter(Question.validation_status == status)
    if qtype:
        query = query.filter(Question.question_type == qtype)
    if q:
        query = query.filter(or_(Question.question_text.ilike(f"%{q}%"),
                                 Question.topic.ilike(f"%{q}%")))
    total = query.count()
    rows = (query.order_by(Question.created_at.desc())
            .offset((page - 1) * page_size).limit(page_size).all())
    return {"total": total, "page": page, "page_size": page_size,
            "items": [q_out(r) for r in rows]}


@router.get("/questions/{qid}")
def get_question(qid: str, db: Session = Depends(get_db),
                 user: User = Depends(current_user)):
    q = db.get(Question, qid)
    if not q or q.owner_id != user.id:
        raise HTTPException(404, "Question not found")
    return q_out(q)


class QuestionPatch(BaseModel):
    question_text: str | None = None
    options: list[dict] | None = None
    correct_answer: dict | None = None
    explanation: str | None = None
    subject: str | None = None
    chapter: str | None = None
    topic: str | None = None
    difficulty: str | None = None
    validation_status: str | None = None


@router.patch("/questions/{qid}")
def patch_question(qid: str, body: QuestionPatch, db: Session = Depends(get_db),
                   user: User = Depends(current_user)):
    q = db.get(Question, qid)
    if not q or q.owner_id != user.id:
        raise HTTPException(404, "Question not found")
    for field, value in body.model_dump(exclude_none=True).items():
        setattr(q, field, value)
    if body.validation_status == "validated":
        q.ai_confidence = 1.0  # human approved
    db.commit()
    return q_out(q)


@router.delete("/questions/{qid}")
def delete_question(qid: str, db: Session = Depends(get_db),
                    user: User = Depends(current_user)):
    q = db.get(Question, qid)
    if not q or q.owner_id != user.id:
        raise HTTPException(404, "Question not found")
    db.delete(q)
    db.commit()
    return {"deleted": qid}
