from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import Exam, ExamQuestion, Question, User
from ..services.evaluation import DEFAULT_MARKING
from ..services.exam_generator import select_questions
from .auth import current_user

router = APIRouter(prefix="/api/v1", tags=["exams"])


class ManualExamIn(BaseModel):
    name: str
    duration_minutes: int
    question_ids: list[str]
    marking_scheme: dict | None = None


class AutoExamIn(BaseModel):
    name: str
    duration_minutes: int
    count: int
    subjects: list[str] | None = None
    chapters: list[str] | None = None
    difficulty_mix: dict | None = None  # {"easy":0.2,"medium":0.5,"hard":0.3}
    marking_scheme: dict | None = None


def exam_out(e: Exam, db: Session) -> dict:
    n = db.query(ExamQuestion).filter(ExamQuestion.exam_id == e.id).count()
    return {"id": e.id, "name": e.name, "duration_seconds": e.duration_seconds,
            "question_count": n, "marking_scheme": e.marking_scheme,
            "config": e.config,
            "created_at": e.created_at.isoformat() if e.created_at else None}


@router.post("/exams")
def create_exam(body: ManualExamIn, db: Session = Depends(get_db),
                user: User = Depends(current_user)):
    qs = (db.query(Question)
          .filter(Question.id.in_(body.question_ids), Question.owner_id == user.id).all())
    if len(qs) != len(set(body.question_ids)) or not qs:
        raise HTTPException(400, "Some questions were not found")
    exam = Exam(owner_id=user.id, name=body.name.strip(),
                duration_seconds=body.duration_minutes * 60,
                marking_scheme=body.marking_scheme or DEFAULT_MARKING,
                config={"mode": "manual"})
    db.add(exam)
    db.flush()
    order = {qid: i for i, qid in enumerate(body.question_ids)}
    for q in qs:
        db.add(ExamQuestion(exam_id=exam.id, question_id=q.id, position=order[q.id]))
    db.commit()
    return exam_out(exam, db)


@router.post("/exams/generate")
def generate_exam(body: AutoExamIn, db: Session = Depends(get_db),
                  user: User = Depends(current_user)):
    qs = select_questions(db, user.id, subjects=body.subjects, chapters=body.chapters,
                          difficulty_mix=body.difficulty_mix, count=body.count)
    if not qs:
        raise HTTPException(400, "No matching questions in your bank. Upload or relax filters.")
    exam = Exam(owner_id=user.id, name=body.name.strip(),
                duration_seconds=body.duration_minutes * 60,
                marking_scheme=body.marking_scheme or DEFAULT_MARKING,
                config={"mode": "auto", "subjects": body.subjects,
                        "chapters": body.chapters, "difficulty_mix": body.difficulty_mix,
                        "requested": body.count, "selected": len(qs)})
    db.add(exam)
    db.flush()
    for i, q in enumerate(qs):
        db.add(ExamQuestion(exam_id=exam.id, question_id=q.id, position=i))
    db.commit()
    return exam_out(exam, db)


@router.get("/exams")
def list_exams(db: Session = Depends(get_db), user: User = Depends(current_user)):
    exams = (db.query(Exam).filter(Exam.owner_id == user.id)
             .order_by(Exam.created_at.desc()).all())
    return [exam_out(e, db) for e in exams]


@router.get("/exams/{exam_id}")
def get_exam(exam_id: str, db: Session = Depends(get_db),
             user: User = Depends(current_user)):
    e = db.get(Exam, exam_id)
    if not e or e.owner_id != user.id:
        raise HTTPException(404, "Exam not found")
    return exam_out(e, db)


@router.delete("/exams/{exam_id}")
def delete_exam(exam_id: str, db: Session = Depends(get_db),
                user: User = Depends(current_user)):
    e = db.get(Exam, exam_id)
    if not e or e.owner_id != user.id:
        raise HTTPException(404, "Exam not found")
    db.delete(e)
    db.commit()
    return {"deleted": exam_id}
