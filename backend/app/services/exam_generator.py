"""Auto exam generation — constraint-based selection from the question bank."""
from __future__ import annotations
import random
from sqlalchemy.orm import Session
from sqlalchemy import and_
from ..models import Question


def select_questions(db: Session, owner_id: str, *, subjects: list[str] | None,
                     chapters: list[str] | None, difficulty_mix: dict | None,
                     count: int, include_unvalidated: bool = False) -> list[Question]:
    q = db.query(Question).filter(Question.owner_id == owner_id)
    if not include_unvalidated:
        # low-confidence questions never enter mock tests automatically
        q = q.filter(Question.validation_status.in_(["validated", "needs_review"]))
    if subjects:
        q = q.filter(Question.subject.in_(subjects))
    if chapters:
        q = q.filter(Question.chapter.in_(chapters))
    pool = q.all()
    if not pool:
        return []

    mix = difficulty_mix or {"easy": 0.3, "medium": 0.5, "hard": 0.2}
    total = sum(mix.values()) or 1
    mix = {k: v / total for k, v in mix.items()}

    by_diff = {"easy": [], "medium": [], "hard": []}
    for question in pool:
        by_diff.setdefault(question.difficulty, by_diff["medium"]).append(question)

    chosen: list[Question] = []
    for diff, frac in mix.items():
        want = round(count * frac)
        bucket = by_diff.get(diff, [])
        random.shuffle(bucket)
        chosen.extend(bucket[:want])

    # top-up / trim to exactly `count`
    if len(chosen) < count:
        remaining = [p for p in pool if p not in chosen]
        random.shuffle(remaining)
        chosen.extend(remaining[: count - len(chosen)])
    random.shuffle(chosen)
    return chosen[:count]
