"""Deterministic math validation — SymPy is the final arbiter.

Used both at ingestion (verify LLM answers, option sanity) and at
evaluation (numerical-equivalence grading, e.g. '2pi' == 6.283).
"""
from __future__ import annotations
import re
from sympy import simplify, N
from sympy.parsing.sympy_parser import (parse_expr, standard_transformations,
                                        implicit_multiplication_application,
                                        convert_xor)

TRANSFORMS = standard_transformations + (implicit_multiplication_application, convert_xor)

_CLEAN = [
    (r"\\pi", "pi"), (r"π", "pi"), (r"\\sqrt", "sqrt"), (r"\\frac", ""),
    (r"\$", ""), (r"\\left|\\right", ""), (r"\s+", " "),
    (r"°", "*pi/180"), (r"√", "sqrt"), (r"×", "*"), (r"÷", "/"),
    # strip common units so "16 μC" or "4 m/s" parse numerically
    (r"(?i)\b(μC|uC|mC|nC|pF|μF|uF|nF|m/s\^?2?|m/s|km/h|rad/s|N/m|J|W|V|A|T|Wb|Hz|K|mol|g|kg|cm|mm|nm|m|s|Ω|ohm|eV)\b", ""),
]


def parse_answer(text: str):
    """Parse a human/LLM answer string into a SymPy expression, or None."""
    if text is None:
        return None
    s = str(text).strip()
    for pat, rep in _CLEAN:
        s = re.sub(pat, rep, s)
    s = s.strip().rstrip(".")
    if not s:
        return None
    try:
        return parse_expr(s, transformations=TRANSFORMS, evaluate=True)
    except Exception:
        return None


def numeric_value(text: str) -> float | None:
    e = parse_answer(text)
    if e is None:
        return None
    try:
        v = complex(N(e))
        if abs(v.imag) > 1e-9:
            return None
        return float(v.real)
    except Exception:
        return None


def equivalent(a: str, b: str, rel_tol: float = 0.005) -> bool | None:
    """True/False if both sides parse; None if undecidable (non-math text)."""
    ea, eb = parse_answer(a), parse_answer(b)
    if ea is None or eb is None:
        return None
    try:
        if simplify(ea - eb) == 0:
            return True
    except Exception:
        pass
    va, vb = numeric_value(a), numeric_value(b)
    if va is None or vb is None:
        return None
    if vb == 0:
        return abs(va) < 1e-9
    return abs(va - vb) / abs(vb) <= rel_tol


def check_options(options: list[dict], correct_key: str,
                  expected_answer: str | None) -> dict:
    """Sanity-check a generated/extracted option set."""
    notes: dict = {"unique": True, "count_ok": True, "answer_matches": None}
    keys = [o.get("key") for o in options or []]
    texts = [str(o.get("text", "")).strip() for o in options or []]
    notes["count_ok"] = len(options or []) == 4 and sorted(keys) == ["A", "B", "C", "D"]
    # duplicate detection (mathematical, not just string)
    vals = [numeric_value(t) for t in texts]
    seen: list = []
    for t, v in zip(texts, vals):
        probe = round(v, 9) if v is not None else t.lower()
        if probe in seen:
            notes["unique"] = False
        seen.append(probe)
    if expected_answer is not None and correct_key in (keys or []):
        chosen = texts[keys.index(correct_key)]
        notes["answer_matches"] = equivalent(chosen, expected_answer)
    return notes


def confidence_score(*, printed_answer: bool, sympy_check: bool | None,
                     agreement: float | None, option_notes: dict | None,
                     extraction_ok: bool) -> tuple[float, str]:
    """Combine validation signals → (confidence 0..1, validation_status)."""
    score = 0.5
    if printed_answer:
        score += 0.25
    if sympy_check is True:
        score += 0.25
    elif sympy_check is False:
        score -= 0.35
    if agreement is not None:
        score += (agreement - 0.5) * 0.4
    if option_notes:
        if not option_notes.get("unique", True) or not option_notes.get("count_ok", True):
            score -= 0.25
        if option_notes.get("answer_matches") is False:
            score -= 0.35
    if not extraction_ok:
        score -= 0.2
    score = max(0.0, min(1.0, score))
    if score >= 0.85:
        status = "validated"
    elif score >= 0.6:
        status = "needs_review"
    else:
        status = "low_confidence"
    return round(score, 3), status
