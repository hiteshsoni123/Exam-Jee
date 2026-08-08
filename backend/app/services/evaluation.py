"""Evaluation engine — deterministic, no AI in the loop.

Compares stored answers, applies the JEE marking scheme, computes
aggregates for the result dashboard.
"""
from __future__ import annotations
from ..validation.math_validator import equivalent

DEFAULT_MARKING = {
    "single_correct":   {"correct": 4, "wrong": -1, "unattempted": 0},
    "multiple_correct": {"correct": 4, "wrong": -2, "unattempted": 0},
    "numerical":        {"correct": 4, "wrong": 0,  "unattempted": 0},
    "assertion_reason": {"correct": 4, "wrong": -1, "unattempted": 0},
}


def grade_answer(question, user_answer: dict | None, scheme: dict) -> tuple[bool | None, float]:
    """Returns (is_correct | None if unattempted, marks)."""
    rules = scheme.get(question.question_type) or DEFAULT_MARKING["single_correct"]
    if not user_answer or (not user_answer.get("keys") and user_answer.get("value") in (None, "")):
        return None, rules.get("unattempted", 0)

    correct = question.correct_answer or {}
    if question.question_type == "numerical" and user_answer.get("value") is not None:
        target = correct.get("exact") or correct.get("value")
        tol = float(correct.get("tolerance", 0.01))
        ok = equivalent(str(user_answer["value"]), str(target), rel_tol=max(tol, 0.005))
        ok = bool(ok)
    elif user_answer.get("keys"):
        ok = sorted(k.upper() for k in user_answer["keys"]) == \
             sorted(k.upper() for k in correct.get("keys", []))
    else:
        ok = False
    return ok, rules["correct"] if ok else rules["wrong"]


def max_marks(question, scheme: dict) -> float:
    rules = scheme.get(question.question_type) or DEFAULT_MARKING["single_correct"]
    return rules["correct"]


def aggregate(rows: list[dict]) -> dict:
    """rows: [{subject, chapter, topic, difficulty, is_correct, marks, time_spent_s}]"""
    def bucket(keyfn):
        out: dict[str, dict] = {}
        for r in rows:
            k = keyfn(r)
            b = out.setdefault(k, {"correct": 0, "incorrect": 0, "unattempted": 0,
                                   "marks": 0.0, "time_spent_s": 0})
            if r["is_correct"] is True:
                b["correct"] += 1
            elif r["is_correct"] is False:
                b["incorrect"] += 1
            else:
                b["unattempted"] += 1
            b["marks"] += r["marks"]
            b["time_spent_s"] += r["time_spent_s"]
        for b in out.values():
            att = b["correct"] + b["incorrect"]
            b["accuracy"] = round(100 * b["correct"] / att) if att else 0
        return out

    correct = sum(1 for r in rows if r["is_correct"] is True)
    incorrect = sum(1 for r in rows if r["is_correct"] is False)
    unattempted = sum(1 for r in rows if r["is_correct"] is None)
    attempted = correct + incorrect
    return {
        "total_questions": len(rows),
        "correct": correct,
        "incorrect": incorrect,
        "unanswered": unattempted,
        "accuracy": round(100 * correct / attempted) if attempted else 0,
        "time_taken_s": sum(r["time_spent_s"] for r in rows),
        "by_subject": bucket(lambda r: r["subject"]),
        "by_chapter": bucket(lambda r: f"{r['subject']}|{r['chapter']}"),
        "by_topic": bucket(lambda r: f"{r['subject']}|{r['chapter']}|{r.get('topic') or '-'}"),
        "by_difficulty": bucket(lambda r: r["difficulty"]),
    }
