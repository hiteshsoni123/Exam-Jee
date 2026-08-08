from __future__ import annotations
from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from ..ai.ai_service import AIService
from ..db import get_db
from ..models import (Attempt, AttemptAnswer, Exam, ExamQuestion,
                      PerformanceAnalysis, Question, User, now)
from ..services.evaluation import aggregate, grade_answer, max_marks
from .auth import current_user
from .questions import q_out

router = APIRouter(prefix="/api/v1", tags=["attempts"])


def _exam_questions(db: Session, exam_id: str) -> list[Question]:
    rows = (db.query(Question, ExamQuestion)
            .join(ExamQuestion, ExamQuestion.question_id == Question.id)
            .filter(ExamQuestion.exam_id == exam_id)
            .order_by(ExamQuestion.position).all())
    return [q for q, _ in rows]


def _get_attempt(db: Session, attempt_id: str, user: User) -> Attempt:
    a = db.get(Attempt, attempt_id)
    if not a or a.user_id != user.id:
        raise HTTPException(404, "Attempt not found")
    return a


def _public_question(q: Question) -> dict:
    """Exam-delivery payload — NEVER includes the correct answer/explanation."""
    return {"id": q.id, "question_text": q.question_text,
            "question_type": q.question_type, "options": q.options,
            "subject": q.subject, "chapter": q.chapter, "topic": q.topic,
            "difficulty": q.difficulty, "options_source": q.options_source,
            "ai_generated": q.ai_generated}


# ------------------------------------------------------------------ start
@router.post("/exams/{exam_id}/attempts")
def start_attempt(exam_id: str, db: Session = Depends(get_db),
                  user: User = Depends(current_user)):
    exam = db.get(Exam, exam_id)
    if not exam or exam.owner_id != user.id:
        raise HTTPException(404, "Exam not found")
    questions = _exam_questions(db, exam_id)
    if not questions:
        raise HTTPException(400, "Exam has no questions")

    attempt = Attempt(exam_id=exam_id, user_id=user.id,
                      deadline_at=now() + timedelta(seconds=exam.duration_seconds))
    db.add(attempt)
    db.flush()
    for q in questions:
        db.add(AttemptAnswer(attempt_id=attempt.id, question_id=q.id))
    db.commit()
    return {"attempt_id": attempt.id, "exam_name": exam.name,
            "duration_seconds": exam.duration_seconds,
            "deadline_at": attempt.deadline_at.isoformat() + "Z",
            "server_time": now().isoformat() + "Z",
            "questions": [_public_question(q) for q in questions]}


# ------------------------------------------------------------------ resume
@router.get("/attempts/{attempt_id}")
def get_attempt(attempt_id: str, db: Session = Depends(get_db),
                user: User = Depends(current_user)):
    a = _get_attempt(db, attempt_id, user)
    exam = db.get(Exam, a.exam_id)
    questions = _exam_questions(db, a.exam_id)
    answers = {ans.question_id: ans for ans in
               db.query(AttemptAnswer).filter(AttemptAnswer.attempt_id == a.id).all()}
    time_left = max(0, int((a.deadline_at - now()).total_seconds()))
    if a.status == "in_progress" and time_left == 0:
        _submit(db, a, auto=True)
        db.commit()
    return {"attempt_id": a.id, "exam_id": a.exam_id, "exam_name": exam.name,
            "status": a.status, "time_left_seconds": time_left,
            "server_time": now().isoformat() + "Z",
            "questions": [_public_question(q) for q in questions],
            "answers": {qid: {"answer": ans.answer, "state": ans.state,
                              "time_spent_s": ans.time_spent_s}
                        for qid, ans in answers.items()}}


# ------------------------------------------------------------------ autosave
class AnswerIn(BaseModel):
    answer: dict | None = None       # {"keys":["B"]} | {"value":"2pi"} | None
    state: str = "answered"
    time_spent_s: int = 0


@router.put("/attempts/{attempt_id}/answers/{question_id}")
def save_answer(attempt_id: str, question_id: str, body: AnswerIn,
                db: Session = Depends(get_db), user: User = Depends(current_user)):
    a = _get_attempt(db, attempt_id, user)
    if a.status != "in_progress":
        raise HTTPException(409, "Attempt is already submitted")
    if now() > a.deadline_at:
        _submit(db, a, auto=True)
        db.commit()
        raise HTTPException(409, "Time is over — exam auto-submitted")
    ans = db.get(AttemptAnswer, {"attempt_id": attempt_id, "question_id": question_id})
    if not ans:
        raise HTTPException(404, "Question not in this attempt")
    ans.answer = body.answer
    if body.state in ("not_visited", "visited", "answered", "marked_review",
                      "answered_marked"):
        ans.state = body.state
    ans.time_spent_s = max(ans.time_spent_s, body.time_spent_s)
    db.commit()
    return {"saved": True, "time_left_seconds":
            max(0, int((a.deadline_at - now()).total_seconds()))}


# ------------------------------------------------------------------ submit
def _submit(db: Session, a: Attempt, auto: bool = False) -> None:
    exam = db.get(Exam, a.exam_id)
    scheme = exam.marking_scheme or {}
    questions = {q.id: q for q in _exam_questions(db, a.exam_id)}
    answers = db.query(AttemptAnswer).filter(AttemptAnswer.attempt_id == a.id).all()

    rows, score, mx = [], 0.0, 0.0
    for ans in answers:
        q = questions[ans.question_id]
        is_correct, marks = grade_answer(q, ans.answer, scheme)
        ans.is_correct = is_correct
        ans.marks_awarded = marks
        score += marks
        mx += max_marks(q, scheme)
        rows.append({"subject": q.subject, "chapter": q.chapter, "topic": q.topic,
                     "difficulty": q.difficulty, "is_correct": is_correct,
                     "marks": marks, "time_spent_s": ans.time_spent_s})

    a.status = "auto_submitted" if auto else "submitted"
    a.submitted_at = now()
    a.score = round(score, 2)
    a.max_score = round(mx, 2)
    a.summary = aggregate(rows)
    a.status = "evaluated"


@router.post("/attempts/{attempt_id}/submit")
def submit_attempt(attempt_id: str, db: Session = Depends(get_db),
                   user: User = Depends(current_user)):
    a = _get_attempt(db, attempt_id, user)
    if a.status != "in_progress":
        raise HTTPException(409, "Already submitted")
    _submit(db, a)
    db.commit()
    return {"submitted": True, "score": a.score, "max_score": a.max_score}


# ------------------------------------------------------------------ results
@router.get("/attempts/{attempt_id}/result")
def result(attempt_id: str, db: Session = Depends(get_db),
           user: User = Depends(current_user)):
    a = _get_attempt(db, attempt_id, user)
    if a.status == "in_progress":
        raise HTTPException(409, "Attempt not submitted yet")
    exam = db.get(Exam, a.exam_id)
    return {"attempt_id": a.id, "exam_name": exam.name, "status": a.status,
            "score": a.score, "max_score": a.max_score,
            "started_at": a.started_at.isoformat() + "Z",
            "submitted_at": a.submitted_at.isoformat() + "Z" if a.submitted_at else None,
            "summary": a.summary}


@router.get("/attempts/{attempt_id}/review")
def review(attempt_id: str, db: Session = Depends(get_db),
           user: User = Depends(current_user)):
    a = _get_attempt(db, attempt_id, user)
    if a.status == "in_progress":
        raise HTTPException(409, "Attempt not submitted yet")
    questions = _exam_questions(db, a.exam_id)
    answers = {ans.question_id: ans for ans in
               db.query(AttemptAnswer).filter(AttemptAnswer.attempt_id == a.id).all()}
    out = []
    for q in questions:
        ans = answers.get(q.id)
        out.append({"question": q_out(q, include_answer=True),
                    "user_answer": ans.answer if ans else None,
                    "is_correct": ans.is_correct if ans else None,
                    "marks_awarded": ans.marks_awarded if ans else 0,
                    "time_spent_s": ans.time_spent_s if ans else 0,
                    "state": ans.state if ans else "not_visited"})
    return {"attempt_id": a.id, "items": out}


# ------------------------------------------------------------------ analysis
@router.get("/attempts/{attempt_id}/analysis")
def analysis(attempt_id: str, db: Session = Depends(get_db),
             user: User = Depends(current_user)):
    a = _get_attempt(db, attempt_id, user)
    if a.status == "in_progress":
        raise HTTPException(409, "Attempt not submitted yet")
    existing = (db.query(PerformanceAnalysis)
                .filter(PerformanceAnalysis.attempt_id == a.id).first())
    if existing:
        return {"narrative": existing.narrative, "weak_areas": existing.weak_areas,
                "strong_areas": existing.strong_areas,
                "recommendations": existing.recommendations, "cached": True}

    s = a.summary or {}
    chapters = []
    for key, b in (s.get("by_chapter") or {}).items():
        attempted = b["correct"] + b["incorrect"]
        chapters.append({"chapter": key.split("|")[1], "subject": key.split("|")[0],
                         "attempted": attempted, "correct": b["correct"],
                         "accuracy": b["accuracy"]})
    weak = sorted([c for c in chapters if c["attempted"] > 0],
                  key=lambda c: c["accuracy"])[:5]
    strong = sorted([c for c in chapters if c["attempted"] > 0],
                    key=lambda c: -c["accuracy"])[:5]
    stats = {"score": a.score, "max_score": a.max_score,
             "accuracy": s.get("accuracy"), "correct": s.get("correct"),
             "incorrect": s.get("incorrect"), "unanswered": s.get("unanswered"),
             "time_taken_s": s.get("time_taken_s"),
             "by_difficulty": s.get("by_difficulty"),
             "weak_chapters": weak, "strong_chapters": strong}

    ai = AIService()
    out = ai.analyze_performance(stats)
    pa = PerformanceAnalysis(attempt_id=a.id, narrative=out.get("narrative", ""),
                             weak_areas=out.get("weak_areas", []),
                             strong_areas=out.get("strong_areas", []),
                             recommendations=out.get("recommendations", []),
                             stats_input=stats, model_used=ai.provider.name)
    db.add(pa)
    db.commit()
    return {"narrative": pa.narrative, "weak_areas": pa.weak_areas,
            "strong_areas": pa.strong_areas, "recommendations": pa.recommendations,
            "cached": False}


@router.get("/attempts")
def list_attempts(db: Session = Depends(get_db), user: User = Depends(current_user)):
    rows = (db.query(Attempt, Exam).join(Exam, Exam.id == Attempt.exam_id)
            .filter(Attempt.user_id == user.id)
            .order_by(Attempt.started_at.desc()).limit(50).all())
    return [{"attempt_id": a.id, "exam_id": e.id, "exam_name": e.name,
             "status": a.status, "score": a.score, "max_score": a.max_score,
             "started_at": a.started_at.isoformat() + "Z"} for a, e in rows]
