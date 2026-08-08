# ⚡ JEE AI Prep — AI-Powered JEE Exam Preparation & Evaluation Platform

Upload JEE question papers (images/PDFs) → local open-source AI extracts, classifies
and validates every question → take timed JEE-style mock tests → get automatic
evaluation and personalized AI performance analysis.

**100% free / open-source AI. No paid APIs. Everything runs locally.**

> Full architecture, model evaluation, DB schema, security & roadmap: [`docs/DESIGN.md`](docs/DESIGN.md)

---

## What's implemented (MVP — Phase 1)

| Area | Status |
|---|---|
| Upload single/multiple images & multi-page PDFs | ✅ |
| AI extraction (vision LLM + PDF text-layer hint), original source preserved | ✅ |
| MCQ vs subjective detection; AI generates 4 JEE-style options when missing | ✅ |
| Provenance flags: options/answer `extracted` vs `ai_generated` — visible in UI | ✅ |
| JEE classification against a fixed syllabus taxonomy (subject → chapter → topic, difficulty, type) | ✅ |
| Deterministic validation: SymPy answer checks, option sanity, self-consistency voting → `Validated / Needs Review / Low Confidence` | ✅ |
| Question Bank: search, filters, source-image verification, approve/reject | ✅ |
| Exam generator: subjects/chapters/difficulty-mix constraints, JEE Main marking (+4/−1) | ✅ |
| Exam interface: palette states, server-authoritative timer, autosave (refresh-proof), mark-for-review, submit confirmation, auto-submit at 0:00 | ✅ |
| Evaluation engine (no AI in the loop; SymPy numerical equivalence — `2π ≡ 6.283`) | ✅ |
| Result dashboard: score, accuracy, subject/chapter/topic/difficulty tables, time per question | ✅ |
| Question review: your answer vs correct answer + explanation | ✅ |
| AI performance analysis: weak/strong areas + recommendations from actual stats | ✅ |
| JWT auth, per-user data isolation | ✅ |

## Architecture (short version)

```
Next.js ──/api proxy──▶ FastAPI ──▶ AIService (provider-agnostic)
                          │             ├── OllamaProvider  (qwen3-vl + qwen3 + deepseek-r1)
                          │             └── MockProvider    (deterministic demo fixtures)
                          ├── Ingestion pipeline (PyMuPDF → vision LLM → classify → solve →
                          │    options → SymPy validation → confidence → SQLite/PostgreSQL)
                          └── Evaluation engine (pure Python + SymPy, zero AI at exam time)
```

- **`AI_PROVIDER=auto`**: uses Ollama when reachable, otherwise falls back to the
  mock provider so the whole app still runs (clearly labelled on the dashboard).
- Correct answers are **frozen at ingestion** and never re-asked from the LLM.
- Low-confidence questions are excluded from auto-generated mock tests.

## Run locally

### 1. Install Ollama + models (for real AI; skip to try the demo mock mode)

```bash
# https://ollama.com/download
ollama pull qwen3-vl:8b      # vision — question extraction from images/PDFs
ollama pull qwen3:8b         # text — classification, options, explanations
ollama pull deepseek-r1:7b   # verifier — independent second solver
```
Low-VRAM (8 GB) alternative: `qwen3-vl:4b` / `qwen2.5vl:7b` + `qwen3:4b`, and set
`SELF_CONSISTENCY_K=0` for speed.

### 2. Backend

```bash
cd backend
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env                                 # edit SECRET_KEY etc.
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

### 3. Frontend

```bash
cd frontend
npm install
npm run dev            # http://localhost:3000
```

### Or docker-compose (with PostgreSQL)

```bash
docker compose up --build
```

## Demo account (seeded in this workspace preview)

```
email:    student@demo.com
password: demo123
```
The preview sandbox has no GPU/Ollama, so it runs in **mock AI mode** — uploads
produce realistic fixture questions so every screen and flow is testable. On your
machine with Ollama running, the same uploads go through the real vision model.

## Project layout

```
backend/app/ai/          provider abstraction (ollama/mock) + AIService + prompts
backend/app/ingestion/   PDF/image processing + extraction pipeline
backend/app/validation/  SymPy math validation + confidence scoring
backend/app/services/    evaluation engine, exam generator
backend/app/routers/     auth, uploads, questions, exams, attempts, health
frontend/src/app/        login, dashboard, upload, bank, exams, exam/[id], results/[id]
docs/DESIGN.md           full design document (models, schema, security, roadmap)
```

## Roadmap (Phase 2+)

PaddleOCR assist · KaTeX math rendering · question bounding-box crops ·
multiple-correct & assertion-reason partial marking (JEE Advanced) ·
numerical-entry sections · adaptive weak-topic practice · percentile estimation ·
spaced-repetition re-attempts · teacher/multi-user mode.
