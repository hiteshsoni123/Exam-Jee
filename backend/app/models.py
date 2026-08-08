import uuid
from datetime import datetime, timezone
from sqlalchemy import (Column, String, Integer, Float, Boolean, Text, DateTime,
                        ForeignKey, JSON)
from sqlalchemy.orm import relationship
from .db import Base


def uid() -> str:
    return uuid.uuid4().hex


def now() -> datetime:
    # naive UTC everywhere (SQLite-friendly; Postgres works too)
    return datetime.now(timezone.utc).replace(tzinfo=None)


class User(Base):
    __tablename__ = "users"
    id = Column(String, primary_key=True, default=uid)
    email = Column(String, unique=True, nullable=False, index=True)
    password_hash = Column(String, nullable=False)
    full_name = Column(String, nullable=False)
    role = Column(String, default="student")
    created_at = Column(DateTime, default=now)


class Upload(Base):
    __tablename__ = "uploads"
    id = Column(String, primary_key=True, default=uid)
    user_id = Column(String, ForeignKey("users.id"), nullable=False)
    filename = Column(String, nullable=False)
    file_type = Column(String, nullable=False)  # image | pdf
    storage_path = Column(String, nullable=False)
    page_count = Column(Integer, default=1)
    sha256 = Column(String)
    created_at = Column(DateTime, default=now)


class IngestionJob(Base):
    __tablename__ = "ingestion_jobs"
    id = Column(String, primary_key=True, default=uid)
    upload_id = Column(String, ForeignKey("uploads.id"), nullable=False)
    user_id = Column(String, ForeignKey("users.id"), nullable=False)
    status = Column(String, default="queued")  # queued|processing|completed|failed|partial
    progress = Column(JSON, default=dict)
    error = Column(Text)
    extracted_count = Column(Integer, default=0)
    started_at = Column(DateTime)
    finished_at = Column(DateTime)


class Question(Base):
    __tablename__ = "questions"
    id = Column(String, primary_key=True, default=uid)
    owner_id = Column(String, ForeignKey("users.id"), nullable=False, index=True)
    upload_id = Column(String, ForeignKey("uploads.id"))
    source_page = Column(Integer)
    source_image_path = Column(String)          # page image the question came from
    original_text = Column(Text)                # verbatim extraction
    question_text = Column(Text, nullable=False)
    question_type = Column(String, default="single_correct")
    options = Column(JSON)                      # [{key,text}...] or None
    correct_answer = Column(JSON, nullable=False)  # {"keys":["C"]} | {"value":"6.28","exact":"2*pi","tolerance":0.01}
    explanation = Column(Text)
    subject = Column(String, nullable=False, index=True)
    chapter = Column(String, nullable=False, index=True)
    topic = Column(String)
    difficulty = Column(String, default="medium", index=True)
    options_source = Column(String, default="extracted")   # extracted | ai_generated
    answer_source = Column(String, default="extracted")    # extracted | ai_generated
    ai_generated = Column(Boolean, default=False)
    ai_confidence = Column(Float)
    validation_status = Column(String, default="needs_review")  # validated|needs_review|low_confidence|rejected
    validation_notes = Column(JSON)
    model_used = Column(String)
    created_at = Column(DateTime, default=now)


class Exam(Base):
    __tablename__ = "exams"
    id = Column(String, primary_key=True, default=uid)
    owner_id = Column(String, ForeignKey("users.id"), nullable=False, index=True)
    name = Column(String, nullable=False)
    duration_seconds = Column(Integer, nullable=False)
    marking_scheme = Column(JSON, nullable=False)
    config = Column(JSON)
    created_at = Column(DateTime, default=now)
    questions = relationship("ExamQuestion", cascade="all, delete-orphan",
                             order_by="ExamQuestion.position")


class ExamQuestion(Base):
    __tablename__ = "exam_questions"
    exam_id = Column(String, ForeignKey("exams.id"), primary_key=True)
    question_id = Column(String, ForeignKey("questions.id"), primary_key=True)
    position = Column(Integer, nullable=False)


class Attempt(Base):
    __tablename__ = "attempts"
    id = Column(String, primary_key=True, default=uid)
    exam_id = Column(String, ForeignKey("exams.id"), nullable=False)
    user_id = Column(String, ForeignKey("users.id"), nullable=False, index=True)
    status = Column(String, default="in_progress")  # in_progress|submitted|auto_submitted|evaluated
    started_at = Column(DateTime, default=now)
    deadline_at = Column(DateTime, nullable=False)
    submitted_at = Column(DateTime)
    score = Column(Float)
    max_score = Column(Float)
    summary = Column(JSON)


class AttemptAnswer(Base):
    __tablename__ = "attempt_answers"
    attempt_id = Column(String, ForeignKey("attempts.id"), primary_key=True)
    question_id = Column(String, ForeignKey("questions.id"), primary_key=True)
    answer = Column(JSON)
    state = Column(String, default="not_visited")
    time_spent_s = Column(Integer, default=0)
    is_correct = Column(Boolean)
    marks_awarded = Column(Float)


class PerformanceAnalysis(Base):
    __tablename__ = "performance_analyses"
    id = Column(String, primary_key=True, default=uid)
    attempt_id = Column(String, ForeignKey("attempts.id"), nullable=False, unique=True)
    narrative = Column(Text, nullable=False)
    weak_areas = Column(JSON, default=list)
    strong_areas = Column(JSON, default=list)
    recommendations = Column(JSON, default=list)
    stats_input = Column(JSON)
    model_used = Column(String)
    created_at = Column(DateTime, default=now)
