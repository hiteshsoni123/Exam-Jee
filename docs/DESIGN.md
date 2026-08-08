# AI-Powered JEE Exam Preparation & Evaluation System
## Complete Design Document (Phase 0 — pre-implementation)

**Version:** 1.0 · **Date:** 2026-08-08 · **Constraint:** 100% free / open-source AI, runs locally, zero paid APIs.

---

## Table of Contents

1. [System Architecture](#1-system-architecture)
2. [Recommended Free AI Models](#2-recommended-free-ai-models)
3. [Hardware Requirements](#3-hardware-requirements)
4. [Database Schema](#4-database-schema)
5. [API Structure](#5-api-structure)
6. [Folder Structure](#6-folder-structure)
7. [AI Processing Pipeline](#7-ai-processing-pipeline)
8. [Security Considerations](#8-security-considerations)
9. [Cost Analysis](#9-cost-analysis)
10. [MVP Development Roadmap](#10-mvp-development-roadmap)

---

## 1. System Architecture

### 1.1 High-level architecture

```
┌────────────────────────────────────────────────────────────────────┐
│                          BROWSER (Student)                         │
│         Next.js / React SPA — responsive (desktop/tablet/mobile)   │
└───────────────────────────────┬────────────────────────────────────┘
                                │ HTTPS + JWT
┌───────────────────────────────▼────────────────────────────────────┐
│                     BACKEND API — FastAPI (Python)                 │
│  ┌──────────┐ ┌──────────┐ ┌───────────┐ ┌──────────┐ ┌─────────┐  │
│  │ Auth     │ │ Uploads  │ │ Questions │ │ Exams    │ │ Results │  │
│  │ (JWT)    │ │ Router   │ │ Router    │ │ Router   │ │ Router  │  │
│  └──────────┘ └────┬─────┘ └───────────┘ └──────────┘ └─────────┘  │
│                    │ enqueue job                                   │
│  ┌─────────────────▼───────────────────────────────────────────┐   │
│  │       ASYNC WORKER (job queue: Redis/RQ, or in-proc MVP)    │   │
│  │                                                             │   │
│  │  Ingestion Pipeline (per file):                             │   │
│  │  PDF/Image Processor → Vision/OCR → Question Extractor →    │   │
│  │  JEE Classifier → Option Generator → Answer + Explanation → │   │
│  │  Deterministic Validator (SymPy) → Confidence Scorer → DB   │   │
│  └───────────────────────┬─────────────────────────────────────┘   │
│                          │                                         │
│  ┌───────────────────────▼─────────────────────────────────────┐   │
│  │  AI SERVICE (provider-agnostic abstraction layer)           │   │
│  │  AIProvider interface → OllamaProvider │ OpenAI-compatible  │   │
│  │  │ MockProvider (dev/tests) — swap via config, no rewrites  │   │
│  └───────────────────────┬─────────────────────────────────────┘   │
└──────────────────────────┼─────────────────────────────────────────┘
                           │ HTTP :11434
              ┌────────────▼────────────┐      ┌────────────────────┐
              │  OLLAMA (local runtime) │      │  PostgreSQL 16     │
              │  qwen3-vl (vision)      │      │  + local file store│
              │  qwen3 / deepseek-r1    │      │  (original uploads)│
              │  (text/reasoning)       │      └────────────────────┘
              └─────────────────────────┘
```

### 1.2 Key architectural decisions

| Decision | Choice | Why |
|---|---|---|
| AI access pattern | **Provider interface** (`AIProvider` ABC) | Swap Ollama ↔ vLLM ↔ llama.cpp ↔ any OpenAI-compatible server by changing one env var. No app rewrite. |
| Ingestion | **Async job queue** | Vision inference takes 5–60 s/page on consumer GPUs. Uploads return a `job_id`; the UI polls processing status. |
| Question truth | **Answers frozen at ingestion time** | Evaluation NEVER re-asks the LLM. It compares against the stored, validated answer. Deterministic, fast, hallucination-free at exam time. |
| Original preservation | **Immutable source files + crop per question** | Every question row links to the original file + page number + bounding-box crop image, so the student can always verify AI's reading. |
| Validation | **LLM proposes, SymPy disposes** | For numerical/math questions the LLM's answer is re-derived/checked with SymPy. Mismatch ⇒ `NEEDS_REVIEW`, never silently trusted. |
| Exam state | **Server-authoritative timer + client autosave** | Answers autosaved to server on every change + localStorage backup. Refresh-proof. Server enforces the deadline, not the browser. |
| Provenance flags | `options_source: EXTRACTED \| AI_GENERATED`, `answer_source: EXTRACTED \| AI_GENERATED \| VERIFIED` | Requirement §1 & §18 — always visible in UI. |

### 1.3 Component responsibilities

- **PDF/Image Processor** — PyMuPDF renders PDF pages to 200–300 DPI PNGs; native PDF text layer (if present) is extracted too and given to the model as a hint. Images are normalized (deskew, contrast, resize to model limits) with OpenCV/Pillow.
- **Vision/OCR stage** — primary: vision LLM reads the page directly (best for math notation, diagrams, multi-column JEE papers). Fallback/assist: PaddleOCR text is injected into the prompt to anchor the LLM and reduce hallucinated digits.
- **Question Extractor** — one structured-output call per page: returns a JSON array of question objects (text in LaTeX-friendly markdown, options if printed, any printed answer key, diagram flag, bounding boxes).
- **JEE Classifier** — subject/chapter/topic/difficulty/question-type against a **fixed JEE syllabus taxonomy** (shipped as JSON; the LLM must choose from the list, not invent labels — kills taxonomy hallucination).
- **Option/Answer/Explanation Generator** — only runs when options are missing. Prompted with JEE distractor-design rules (sign errors, unit slips, common formula mistakes) so distractors are plausible, not random.
- **Deterministic Validator** — SymPy equivalence checks, numeric recomputation, option-uniqueness checks, self-consistency voting (ask k=3 times, require agreement). Produces `validation_status` + `ai_confidence`.
- **Evaluation Engine** — pure Python, no AI: marking scheme application, numerical-equivalence via SymPy (`2π ≡ 6.283…` within tolerance), subject/chapter/topic/difficulty aggregation.
- **AI Performance Analyst** — post-exam: receives *computed statistics only* (not raw hopes), asks the text LLM to write the personalized narrative + recommendations. Numbers come from SQL; words come from the LLM.

---

## 2. Recommended Free AI Models

All models below are open-weight, free, and run locally through Ollama. (Landscape as of mid-2026.)

### 2.1 Primary recommendation

| Role | Model (Ollama tag) | Size (Q4) | Why |
|---|---|---|---|
| **Vision / question extraction** | `qwen3-vl:8b` | ~6 GB VRAM | Current best small open VLM for document OCR + math-from-image; successor to Qwen2.5-VL which already scored 95.7 DocVQA / 68 MathVista at 7B. Excellent with printed Hindi/English JEE papers and LaTeX output. |
| **Text reasoning / options, answers, explanations** | `qwen3:8b` (or `qwen3:30b` MoE if RAM allows) | ~5 GB / ~19 GB | Strong math + instruction following, reliable JSON mode. |
| **Hard math verification (second opinion)** | `deepseek-r1:7b` or `deepseek-r1:14b` | ~4.4 / ~9 GB | Best local chain-of-thought math at small sizes — used as the independent solver in cross-check voting. |
| **OCR assist (CPU, optional)** | PaddleOCR (PP-OCRv4/v5) | CPU-only OK | Fast, accurate printed-text OCR; anchors the VLM prompt; also powers a no-GPU degraded mode. |
| **Math validation** | SymPy | CPU | Deterministic symbolic/numeric equivalence — the final arbiter for numerical answers. |

### 2.2 Alternatives by hardware tier

| Tier | Vision model | Text model | Notes |
|---|---|---|---|
| Low (8 GB VRAM / 16 GB RAM) | `qwen3-vl:4b` or `qwen2.5vl:7b` | `qwen3:4b`, `deepseek-r1:7b` | Fully usable; slower, slightly lower extraction accuracy on dense pages. |
| Mid (12–16 GB VRAM) | `qwen3-vl:8b` | `qwen3:8b` + `deepseek-r1:14b` | **Sweet spot. Recommended target.** |
| High (24 GB+ VRAM) | `qwen3-vl:32b` | `qwen3:30b` / `gpt-oss:20b` | Near-frontier extraction quality; fewer manual reviews. |
| CPU-only | PaddleOCR + `qwen3:4b` (slow) | same | Degraded mode: OCR-first, text-LLM structuring; no diagram understanding. |

Also viable: `gemma3:12b/27b` (good vision, very good multilingual), `minicpm-v:8b` (light, strong OCR), `llama3.2-vision:11b` (weaker on math notation — not recommended as primary). Dedicated OCR VLMs (`dots.ocr`, olmOCR-2, PaddleOCR-VL) are excellent page-to-markdown converters and can be added later as a pre-processing option.

### 2.3 Model-swap mechanism

```env
AI_PROVIDER=ollama                # ollama | openai_compatible | mock
OLLAMA_BASE_URL=http://localhost:11434
VISION_MODEL=qwen3-vl:8b
TEXT_MODEL=qwen3:8b
VERIFIER_MODEL=deepseek-r1:7b
```
Every AI call goes through `AIService` → `AIProvider.chat(messages, images, json_schema)`. Changing models = editing `.env`. Changing runtimes = one new provider class (~50 lines), because vLLM/llama.cpp/LM Studio all expose OpenAI-compatible endpoints.

---

## 3. Hardware Requirements

| Component | Minimum | Recommended | Comfortable |
|---|---|---|---|
| GPU | none (CPU degraded mode) | NVIDIA 12 GB (RTX 3060 12G / 4070) | RTX 3090/4090 24 GB |
| RAM | 16 GB | 32 GB | 64 GB |
| Disk | 30 GB free (models ~15 GB) | 100 GB SSD | NVMe |
| CPU | 4 cores | 8 cores | 12+ |
| OS | Windows/Linux/macOS (Ollama supports all; Apple M-series 16 GB+ unified memory works well) | | |

**Expected throughput (mid tier, qwen3-vl:8b):** ~10–30 s per question-paper page for extraction; a 30-question paper processes in ~5–15 min including validation. CPU-only: 5–10× slower — still fine as an overnight batch, unusable interactively.

---

## 4. Database Schema

PostgreSQL 16. (MVP may start on SQLite with the same SQLAlchemy models — zero schema changes to upgrade.)

```sql
-- USERS ----------------------------------------------------------
CREATE TABLE users (
  id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  email         CITEXT UNIQUE NOT NULL,
  password_hash TEXT NOT NULL,              -- bcrypt/argon2
  full_name     TEXT NOT NULL,
  role          TEXT NOT NULL DEFAULT 'student',  -- student|admin
  created_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- UPLOADS & INGESTION JOBS ---------------------------------------
CREATE TABLE uploads (
  id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id       UUID NOT NULL REFERENCES users(id),
  filename      TEXT NOT NULL,
  file_type     TEXT NOT NULL,              -- image|pdf
  storage_path  TEXT NOT NULL,              -- immutable original
  page_count    INT  NOT NULL DEFAULT 1,
  sha256        TEXT NOT NULL,              -- dedupe
  created_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE ingestion_jobs (
  id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  upload_id     UUID NOT NULL REFERENCES uploads(id),
  status        TEXT NOT NULL DEFAULT 'queued',
                -- queued|processing|completed|failed|partial
  progress      JSONB NOT NULL DEFAULT '{}',  -- {page:3, total:10, stage:"extract"}
  error         TEXT,
  started_at    TIMESTAMPTZ,
  finished_at   TIMESTAMPTZ
);

-- SYLLABUS TAXONOMY (seeded from JSON, fixed vocabulary) ----------
CREATE TABLE syllabus_topics (
  id       SERIAL PRIMARY KEY,
  subject  TEXT NOT NULL,        -- Physics|Chemistry|Mathematics
  chapter  TEXT NOT NULL,        -- e.g. Electrostatics
  topic    TEXT NOT NULL,        -- e.g. Gauss's Law
  UNIQUE (subject, chapter, topic)
);

-- QUESTION BANK ---------------------------------------------------
CREATE TABLE questions (
  id                UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  owner_id          UUID NOT NULL REFERENCES users(id),
  upload_id         UUID REFERENCES uploads(id),        -- NULL if manual
  source_page       INT,
  source_crop_path  TEXT,                 -- cropped image of the original question
  original_text     TEXT,                 -- verbatim extraction (markdown+LaTeX)
  question_text     TEXT NOT NULL,        -- cleaned display text
  question_type     TEXT NOT NULL,        -- single_correct|multiple_correct|numerical|assertion_reason
  options           JSONB,                -- [{key:"A",text:"..."}, ...]; NULL for numerical
  correct_answer    JSONB NOT NULL,       -- {keys:["C"]} or {value:"6.283", tolerance:0.01, exact:"2*pi"}
  explanation       TEXT,
  subject           TEXT NOT NULL,
  chapter           TEXT NOT NULL,
  topic             TEXT,
  difficulty        TEXT NOT NULL,        -- easy|medium|hard
  options_source    TEXT NOT NULL,        -- extracted|ai_generated
  answer_source     TEXT NOT NULL,        -- extracted|ai_generated
  ai_generated      BOOLEAN NOT NULL DEFAULT false,
  ai_confidence     REAL,                 -- 0..1
  validation_status TEXT NOT NULL DEFAULT 'needs_review',
                    -- validated|needs_review|low_confidence|rejected
  validation_notes  JSONB,                -- what checks ran & their results
  model_used        TEXT,
  created_at        TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX idx_q_filter ON questions (owner_id, subject, chapter, difficulty, validation_status);
CREATE INDEX idx_q_search ON questions USING gin (to_tsvector('english', question_text));

-- EXAMS ------------------------------------------------------------
CREATE TABLE exams (
  id               UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  owner_id         UUID NOT NULL REFERENCES users(id),
  name             TEXT NOT NULL,
  duration_seconds INT  NOT NULL,
  marking_scheme   JSONB NOT NULL,
      -- {"single_correct":{"correct":4,"wrong":-1,"unattempted":0},
      --  "numerical":{"correct":4,"wrong":0}, ...}  (JEE Main default)
  config           JSONB,                -- generation spec (subjects, %difficulty, etc.)
  created_at       TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE exam_questions (
  exam_id     UUID NOT NULL REFERENCES exams(id) ON DELETE CASCADE,
  question_id UUID NOT NULL REFERENCES questions(id),
  position    INT  NOT NULL,
  PRIMARY KEY (exam_id, question_id)
);

-- ATTEMPTS ----------------------------------------------------------
CREATE TABLE attempts (
  id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  exam_id       UUID NOT NULL REFERENCES exams(id),
  user_id       UUID NOT NULL REFERENCES users(id),
  status        TEXT NOT NULL DEFAULT 'in_progress',
                -- in_progress|submitted|auto_submitted|evaluated
  started_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
  deadline_at   TIMESTAMPTZ NOT NULL,     -- server-authoritative
  submitted_at  TIMESTAMPTZ,
  score         REAL,
  max_score     REAL,
  summary       JSONB                     -- computed result aggregates
);

CREATE TABLE attempt_answers (
  attempt_id    UUID NOT NULL REFERENCES attempts(id) ON DELETE CASCADE,
  question_id   UUID NOT NULL REFERENCES questions(id),
  answer        JSONB,                    -- {keys:["B"]} | {value:"2pi"} | NULL
  state         TEXT NOT NULL DEFAULT 'not_visited',
                -- not_visited|visited|answered|marked_review|answered_marked
  time_spent_s  INT NOT NULL DEFAULT 0,
  is_correct    BOOLEAN,                  -- filled at evaluation
  marks_awarded REAL,
  PRIMARY KEY (attempt_id, question_id)
);

-- AI ANALYSIS --------------------------------------------------------
CREATE TABLE performance_analyses (
  id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  attempt_id  UUID NOT NULL REFERENCES attempts(id),
  narrative   TEXT NOT NULL,             -- AI-written summary
  weak_areas  JSONB NOT NULL,
  strong_areas JSONB NOT NULL,
  recommendations JSONB NOT NULL,
  stats_input JSONB NOT NULL,            -- exact numbers fed to the LLM (auditability)
  model_used  TEXT,
  created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);
```

---

## 5. API Structure

REST, JSON, JWT bearer auth. Prefix: `/api/v1`.

```
AUTH
  POST   /auth/register                {email, password, full_name}
  POST   /auth/login                   → {access_token, refresh_token}
  POST   /auth/refresh

UPLOAD & INGESTION
  POST   /uploads                      multipart (1..N images / PDFs) → {upload_ids, job_ids}
  GET    /jobs/{job_id}                → {status, progress, extracted_count, errors}
  GET    /uploads/{id}/pages/{n}.png   original page image (auth-protected)

QUESTIONS (Question Bank)
  GET    /questions?subject=&chapter=&topic=&difficulty=&type=&status=&q=&page=
  GET    /questions/{id}               full detail incl. source crop URL + provenance
  PATCH  /questions/{id}               manual edit / approve (sets validation_status)
  DELETE /questions/{id}
  GET    /questions/{id}/source        original crop image
  GET    /syllabus                     the fixed taxonomy tree

EXAMS
  POST   /exams                        manual: {name, duration, question_ids, marking_scheme}
  POST   /exams/generate               auto: {name, subjects, chapters, difficulty_mix,
                                             count, duration}  → selects from bank
  GET    /exams        /exams/{id}
  DELETE /exams/{id}

ATTEMPTS (exam-taking)
  POST   /exams/{id}/attempts          start → {attempt_id, deadline_at, questions[] (no answers!)}
  GET    /attempts/{id}                resume state (answers, states, server time left)
  PUT    /attempts/{id}/answers/{qid}  autosave {answer, state, time_spent_s}  (idempotent)
  POST   /attempts/{id}/submit         lock + evaluate → result summary
  ⚠ server rejects saves after deadline_at; auto-submits on first request past deadline

RESULTS & REVIEW
  GET    /attempts/{id}/result         score card + subject/chapter/topic/difficulty tables
  GET    /attempts/{id}/review         per-question: user answer vs correct + explanation
  GET    /attempts/{id}/analysis       AI narrative (generates on first call, cached)

ADMIN / HEALTH
  GET    /health                       DB + Ollama reachability + loaded models
```

**Rule:** the exam-delivery payload **never contains correct answers or explanations** — they exist only server-side until submission.

---

## 6. Folder Structure

```
jee-ai-platform/
├── docker-compose.yml            # postgres + backend + frontend (+ ollama optional)
├── .env.example
├── backend/
│   ├── pyproject.toml
│   ├── app/
│   │   ├── main.py               # FastAPI app factory
│   │   ├── config.py             # pydantic-settings (env-driven)
│   │   ├── db.py                 # SQLAlchemy engine/session
│   │   ├── models/               # ORM models (mirror of §4)
│   │   ├── schemas/              # Pydantic request/response DTOs
│   │   ├── routers/
│   │   │   ├── auth.py uploads.py questions.py exams.py
│   │   │   ├── attempts.py results.py health.py
│   │   ├── services/
│   │   │   ├── ai/
│   │   │   │   ├── base.py           # AIProvider ABC + JSON-schema chat
│   │   │   │   ├── ollama_provider.py
│   │   │   │   ├── openai_compat_provider.py
│   │   │   │   ├── mock_provider.py  # deterministic fixtures for dev/tests
│   │   │   │   └── ai_service.py     # extract_questions(), classify(), generate_options(),
│   │   │   │                         # generate_answer(), generate_explanation(),
│   │   │   │                         # analyze_performance()
│   │   │   ├── ingestion/
│   │   │   │   ├── pdf_processor.py  # PyMuPDF → page PNGs + text layer
│   │   │   │   ├── image_processor.py# normalize/deskew/crop
│   │   │   │   ├── ocr.py            # PaddleOCR assist (optional)
│   │   │   │   └── pipeline.py       # orchestrates §7 stages
│   │   │   ├── validation/
│   │   │   │   ├── math_validator.py # SymPy equivalence & recompute
│   │   │   │   ├── option_checks.py  # uniqueness, plausibility, key sanity
│   │   │   │   └── confidence.py     # scoring + status decision
│   │   │   ├── exam_generator.py     # constraint-based question selection
│   │   │   ├── evaluation.py         # marking scheme, numeric equivalence
│   │   │   └── analytics.py          # SQL aggregates for results/analysis
│   │   ├── prompts/                  # versioned prompt templates (.md/.json)
│   │   └── data/jee_syllabus.json    # fixed taxonomy
│   ├── storage/                      # originals/, pages/, crops/  (gitignored)
│   └── tests/
├── frontend/
│   ├── package.json  next.config.js
│   ├── src/
│   │   ├── app/                      # Next.js App Router
│   │   │   ├── (auth)/login, register
│   │   │   ├── dashboard/  upload/  bank/  exams/new/
│   │   │   ├── exam/[attemptId]/     # instructions → interface → submit dialog
│   │   │   ├── results/[attemptId]/  # result | review | analysis tabs
│   │   ├── components/               # QuestionPalette, Timer, MathText(KaTeX),
│   │   │   # OptionGroup, ProvenanceBadge, SourceImageViewer, StatsCards...
│   │   ├── lib/api.ts  lib/examStore.ts (Zustand + localStorage persistence)
│   └── ...
└── docs/  (this file, ADRs, prompt changelog)
```

---

## 7. AI Processing Pipeline

Per uploaded file (worker job):

```
1. NORMALIZE      PDF → 300-DPI page PNGs (PyMuPDF) + embedded text layer if any.
                  Images → deskew, denoise, upscale small photos.

2. OCR ASSIST     (optional) PaddleOCR raw text per page → included in prompt as
                  "OCR hint (may contain errors)". Anchors digits/symbols.

3. EXTRACT        Vision LLM, one call per page, strict JSON schema:
                  [{original_text, options?|null, printed_answer?|null,
                    question_type_guess, has_diagram, bbox}]
                  Page image cropped per bbox → saved as source_crop_path.

4. CLASSIFY       Text LLM + fixed syllabus JSON: subject, chapter, topic,
                  difficulty, question_type. Model must pick from enum lists.

5. COMPLETE       If options missing (subjective/numerical→MCQ conversion):
                  a) LLM solves the question step-by-step → candidate answer
                  b) LLM generates 3 JEE-style distractors with stated "error
                     rationale" for each (sign flip, unit slip, half-formula…)
                  If options present but no printed key:
                  a) LLM solves and selects the matching option.

6. VALIDATE       Deterministic layer — no trust in step 5:
                  • SymPy: parse final expression; recompute where the solution
                    reduces to arithmetic/symbolic manipulation; check the chosen
                    option equals the derived value (tolerance-aware).
                  • Self-consistency: solve k=3 times (verifier model included);
                    majority answer must match, else NEEDS_REVIEW.
                  • Option sanity: 4 unique options, exactly one equals the
                    answer, distractors ≠ answer under simplification.
                  • Extraction sanity: LaTeX parses, no truncated text, options
                    A–D present for MCQ.

7. SCORE          ai_confidence = f(agreement rate, sympy check, extraction
                  sanity, printed-key presence).
                  ≥0.85 & all checks pass → validated
                  0.6–0.85 or soft failure → needs_review   (excluded from
                                             "important" mock tests by default)
                  <0.6 → low_confidence    (hidden from exam generator)

8. PERSIST        questions row with full provenance:
                  original file + page + crop + original_text +
                  options_source + answer_source + validation_notes.
```

**Anti-hallucination principles baked in:**
- Fixed taxonomy → no invented chapters.
- Structured outputs (JSON schema enforced by Ollama's `format` parameter) → no free-text parsing bugs.
- Stored answers only at exam time → the LLM is never in the evaluation loop for MCQs.
- SymPy is the final arbiter for numeric equivalence in evaluation (2π ≡ 6.283 at 0.5% tolerance).
- Anything uncertain degrades to **manual review**, never to a silently wrong answer key.

---

## 8. Security Considerations

| Area | Measure |
|---|---|
| Auth | JWT access (15 min) + refresh (7 d) rotation; argon2id password hashing; rate-limited login. |
| Exam integrity | Correct answers never sent to the client pre-submission; server-authoritative deadline; answer saves rejected after deadline; attempt locked on submit. |
| Uploads | MIME + magic-byte checking, size caps (e.g. 25 MB/file), images re-encoded server-side (strips payloads), PDFs parsed only with PyMuPDF (no JS execution), per-user storage quotas, sha256 dedupe. |
| Files | Storage paths are UUIDs outside web root; served only through auth-checked endpoints. |
| Injection | ORM-parameterized SQL; **prompt-injection defense**: uploaded document text is treated as data — system prompts instruct the model to ignore instructions found inside images/PDFs; extraction output is schema-validated before use. |
| API | CORS allowlist, security headers, request size limits, per-user rate limits on AI-heavy endpoints. |
| Privacy | Everything local: no student data or question content ever leaves the machine — inherent benefit of the local-AI requirement. |
| Ops | Ollama bound to localhost only; secrets via env; DB backups. |

---

## 9. Cost Analysis

| Item | Cloud-API approach | This design |
|---|---|---|
| AI inference | GPT-4o-class vision: ~$0.01–0.03/page → ₹2,000–8,000/month at moderate use | **₹0** (local models) |
| Software licenses | — | **₹0** (all OSS: FastAPI, Next.js, PostgreSQL, Ollama, Qwen/DeepSeek weights, PaddleOCR, SymPy — Apache/MIT/BSD) |
| Hardware (one-time, if needed) | — | ₹0 if a 12 GB+ GPU PC exists; else used RTX 3060 12 GB ≈ ₹20–25k |
| Electricity | — | ~₹1–3/hour of active GPU inference |
| Hosting (single-user/local) | — | ₹0 (localhost) |
| Optional multi-user server later | — | ₹1,500–3,000/mo VPS for app+DB, AI stays on a GPU box, or rent GPU only for ingestion bursts |

**Total recurring cost for a single student running locally: effectively ₹0.**

---

## 10. MVP Development Roadmap

### Phase 1 — MVP (target: working end-to-end loop)
| Step | Deliverable |
|---|---|
| 1.1 | Repo scaffold, docker-compose (Postgres), FastAPI + Next.js skeletons, JWT auth |
| 1.2 | Upload endpoint (images + PDFs), PyMuPDF page rendering, original preservation |
| 1.3 | AIService + OllamaProvider + MockProvider; extraction prompt + JSON schema |
| 1.4 | Classification vs fixed syllabus; option/answer generation for optionless questions |
| 1.5 | SymPy validation + confidence scoring + validation_status |
| 1.6 | Question Bank UI (list, filter, detail with original-image side-by-side, approve/edit) |
| 1.7 | Exam creation (manual pick + auto-generate) with JEE Main marking defaults |
| 1.8 | Exam interface: palette states, timer (server deadline + client display), autosave, refresh-proof resume, submit confirmation |
| 1.9 | Evaluation engine + Result dashboard (score, accuracy, subject-wise table) + Question review |

**MVP exit criteria:** upload a scanned JEE paper → get ≥90% of questions correctly extracted or flagged for review → attempt a timed mock → receive correct scores per JEE Main scheme (+4/−1) → review every question against its original image.

### Phase 2 — Intelligence
AI explanations for all questions · chapter/topic/difficulty analytics · time-per-question tracking · weak/strong topic detection · AI narrative analysis · percentile estimation (heuristic).

### Phase 3 — Advanced
Adaptive practice tests (weak-topic weighted selection) · multiple-correct & assertion-reason full support with partial marking (JEE Advanced schemes) · numerical-entry questions with SymPy equivalence grading · personalized preparation plans · spaced-repetition re-attempt queues · multi-user/teacher mode.

---

*End of design document. Next step: Phase 1 implementation (scaffold → ingestion → exam loop).*
