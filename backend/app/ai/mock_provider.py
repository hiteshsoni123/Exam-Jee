"""MockProvider — deterministic fixture AI for development, tests, and demos
where Ollama isn't running. Produces realistic JEE-style output so the full
pipeline (extract → classify → solve → options → validate → exam) can be
exercised end-to-end. Every question it creates is tagged model_used='mock'.
"""
from __future__ import annotations
import hashlib
import json
from typing import Any
from .base import AIProvider

# Sample bank: realistic JEE questions with ground truth the mock "knows".
SAMPLES: list[dict] = [
    {
        "original_text": "A particle moves in a straight line with constant acceleration. It covers 10 m in the 2nd second and 18 m in the 4th second of its motion. The initial velocity of the particle is:",
        "options": [{"key": "A", "text": "2 m/s"}, {"key": "B", "text": "4 m/s"},
                    {"key": "C", "text": "6 m/s"}, {"key": "D", "text": "8 m/s"}],
        "printed_answer": None, "question_type_guess": "single_correct", "has_diagram": False,
        "subject": "Physics", "chapter": "Kinematics", "topic": "Motion in a Straight Line",
        "difficulty": "medium", "answer": {"keys": ["B"]},
        "final_expression": "4",
        "explanation": "Distance in nth second: s_n = u + a(n - 1/2). So u + 1.5a = 10 and u + 3.5a = 18. Subtracting: 2a = 8, a = 4 m/s². Then u = 10 - 1.5(4) = 4 m/s.",
    },
    {
        "original_text": "The value of the integral ∫₀^π x sin(x) dx is:",
        "options": None, "printed_answer": None,
        "question_type_guess": "numerical", "has_diagram": False,
        "subject": "Mathematics", "chapter": "Integral Calculus", "topic": "Definite Integrals",
        "difficulty": "easy", "answer": {"value": "3.1416", "exact": "pi", "tolerance": 0.01},
        "final_expression": "pi",
        "gen_options": [{"key": "A", "text": "π/2"}, {"key": "B", "text": "π"},
                        {"key": "C", "text": "2π"}, {"key": "D", "text": "0"}],
        "gen_answer": {"keys": ["B"]},
        "explanation": "Integrate by parts: ∫x sin x dx = -x cos x + sin x. Evaluating from 0 to π: (-π·cos π + sin π) - (0 + 0) = π. Distractors reflect dropping the boundary term (π/2), doubling (2π), and sign cancellation (0).",
    },
    {
        "original_text": "Two capacitors of 2 μF and 4 μF are connected in series across a 12 V battery. The charge on each capacitor is:",
        "options": [{"key": "A", "text": "8 μC"}, {"key": "B", "text": "16 μC"},
                    {"key": "C", "text": "24 μC"}, {"key": "D", "text": "48 μC"}],
        "printed_answer": "B", "question_type_guess": "single_correct", "has_diagram": False,
        "subject": "Physics", "chapter": "Electrostatics", "topic": "Capacitors",
        "difficulty": "easy", "answer": {"keys": ["B"]},
        "final_expression": "16",
        "explanation": "In series, C_eq = (2×4)/(2+4) = 4/3 μF. Charge is the same on both: Q = C_eq × V = (4/3)(12) = 16 μC.",
    },
    {
        "original_text": "The pH of a 0.001 M HCl solution is:",
        "options": [{"key": "A", "text": "1"}, {"key": "B", "text": "2"},
                    {"key": "C", "text": "3"}, {"key": "D", "text": "11"}],
        "printed_answer": None, "question_type_guess": "single_correct", "has_diagram": False,
        "subject": "Chemistry", "chapter": "Equilibrium", "topic": "pH and Buffers",
        "difficulty": "easy", "answer": {"keys": ["C"]},
        "final_expression": "3",
        "explanation": "HCl is a strong acid, fully dissociated: [H⁺] = 10⁻³ M, so pH = -log(10⁻³) = 3.",
    },
    {
        "original_text": "If the roots of x² - 5x + k = 0 differ by 1, find the value of k.",
        "options": None, "printed_answer": None,
        "question_type_guess": "numerical", "has_diagram": False,
        "subject": "Mathematics", "chapter": "Complex Numbers and Quadratic Equations",
        "topic": "Nature of Roots", "difficulty": "medium",
        "answer": {"value": "6", "exact": "6", "tolerance": 0.001},
        "final_expression": "6",
        "gen_options": [{"key": "A", "text": "4"}, {"key": "B", "text": "5"},
                        {"key": "C", "text": "6"}, {"key": "D", "text": "25/4"}],
        "gen_answer": {"keys": ["C"]},
        "explanation": "Let roots be α, α+1. Sum: 2α+1 = 5 → α = 2. Product: k = α(α+1) = 2×3 = 6. Distractor 25/4 is the discriminant-zero trap; 4 and 5 come from sum/product confusion.",
    },
    {
        "original_text": "A wire of resistance 12 Ω is bent into a circle. The effective resistance between two points at the ends of a diameter is:",
        "options": [{"key": "A", "text": "3 Ω"}, {"key": "B", "text": "6 Ω"},
                    {"key": "C", "text": "12 Ω"}, {"key": "D", "text": "24 Ω"}],
        "printed_answer": None, "question_type_guess": "single_correct", "has_diagram": True,
        "subject": "Physics", "chapter": "Current Electricity", "topic": "Combination of Resistors",
        "difficulty": "medium", "answer": {"keys": ["A"]},
        "final_expression": "3",
        "explanation": "Each half of the circle has resistance 6 Ω. The two halves are in parallel between diameter ends: (6×6)/(6+6) = 3 Ω.",
    },
    {
        "original_text": "The hybridisation of the central atom in SF₆ is:",
        "options": [{"key": "A", "text": "sp³"}, {"key": "B", "text": "sp³d"},
                    {"key": "C", "text": "sp³d²"}, {"key": "D", "text": "sp³d³"}],
        "printed_answer": "C", "question_type_guess": "single_correct", "has_diagram": False,
        "subject": "Chemistry", "chapter": "Chemical Bonding and Molecular Structure",
        "topic": "Hybridisation", "difficulty": "easy", "answer": {"keys": ["C"]},
        "final_expression": None,
        "explanation": "Sulfur in SF₆ has 6 bond pairs and 0 lone pairs → octahedral geometry → sp³d² hybridisation.",
    },
    {
        "original_text": "Evaluate the limit: lim(x→0) (1 - cos 2x) / x².",
        "options": None, "printed_answer": None,
        "question_type_guess": "numerical", "has_diagram": False,
        "subject": "Mathematics", "chapter": "Limits, Continuity and Differentiability",
        "topic": "Limits", "difficulty": "easy",
        "answer": {"value": "2", "exact": "2", "tolerance": 0.001},
        "final_expression": "2",
        "gen_options": [{"key": "A", "text": "0"}, {"key": "B", "text": "1"},
                        {"key": "C", "text": "2"}, {"key": "D", "text": "4"}],
        "gen_answer": {"keys": ["C"]},
        "explanation": "1 - cos 2x = 2sin²x, so the limit is 2·(sin x / x)² → 2·1 = 2. Distractor 4 comes from misusing (2x)²; 1 from forgetting the factor 2.",
    },
]


class MockProvider(AIProvider):
    name = "mock"

    def _pick(self, seed: bytes, n: int) -> list[dict]:
        h = int(hashlib.sha256(seed).hexdigest(), 16)
        start = h % len(SAMPLES)
        return [SAMPLES[(start + i) % len(SAMPLES)] for i in range(n)]

    def chat_json(self, *, model: str, system: str, user: str,
                  images: list[bytes] | None = None,
                  schema_hint: str = "") -> Any:
        task = system.split("\n", 1)[0].replace("TASK=", "").strip()

        if task == "extract":
            seed = images[0] if images else user.encode()
            picked = self._pick(seed, 4)
            return [{k: q[k] for k in ("original_text", "options", "printed_answer",
                                       "question_type_guess", "has_diagram")}
                    for q in picked]

        sample = self._match(user)

        if task == "classify":
            if sample:
                return {k: sample[k] for k in ("subject", "chapter", "topic",
                                               "difficulty")} | {
                    "question_type": sample["question_type_guess"]}
            return {"subject": "Physics", "chapter": "Kinematics",
                    "topic": "Motion in a Straight Line", "difficulty": "medium",
                    "question_type": "single_correct"}

        if task == "solve":
            if sample:
                keys = (sample.get("gen_answer") or sample["answer"]).get("keys")
                return {"answer_key": keys[0] if keys else None,
                        "answer_value": sample["answer"].get("value"),
                        "final_expression": sample.get("final_expression"),
                        "working": sample["explanation"]}
            return {"answer_key": "A", "answer_value": None,
                    "final_expression": None, "working": "Mock solution."}

        if task == "options":
            if sample and sample.get("gen_options"):
                return {"options": sample["gen_options"],
                        "correct_key": sample["gen_answer"]["keys"][0]}
            return {"options": [{"key": "A", "text": "10"}, {"key": "B", "text": "20"},
                                {"key": "C", "text": "30"}, {"key": "D", "text": "40"}],
                    "correct_key": "A"}

        if task == "explain":
            return {"explanation": sample["explanation"] if sample
                    else "Apply the standard result for this topic step by step."}

        if task == "analyze":
            stats = json.loads(user[user.find("{"):user.rfind("}") + 1]) if "{" in user else {}
            weak = stats.get("weak_chapters", [])[:3]
            strong = stats.get("strong_chapters", [])[:3]
            w = ", ".join(c["chapter"] for c in weak) or "none identified"
            s = ", ".join(c["chapter"] for c in strong) or "none identified"
            return {
                "narrative": f"You showed solid command of {s}, but accuracy dropped noticeably in {w}. "
                             f"Overall accuracy was {stats.get('accuracy', 0)}% with "
                             f"{stats.get('unanswered', 0)} questions left unattempted — work on attempt strategy as well as concepts.",
                "weak_areas": [c["chapter"] for c in weak],
                "strong_areas": [c["chapter"] for c in strong],
                "recommendations": [
                    f"Revise core formulas of {weak[0]['chapter']} and solve 25 targeted problems." if weak else
                    "Maintain your streak with a full mock every 3 days.",
                    "Review every incorrect answer in the Question Review tab and note the error type (concept / calculation / silly).",
                    "Attempt the next mock with a strict per-question time budget of 2 minutes.",
                ],
            }

        raise ValueError(f"Mock: unknown task '{task}'")

    def _match(self, user_text: str) -> dict | None:
        for s in SAMPLES:
            probe = s["original_text"][:60]
            if probe in user_text:
                return s
        return None

    def chat_text(self, *, model: str, system: str, user: str) -> str:
        return "Mock text response."
