from __future__ import annotations

import json
from typing import Dict, List

from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session

from . import crud, models, schemas
from .database import Base, SessionLocal, engine, get_db
from .search import LOW_CONFIDENCE_THRESHOLD, rank_questions


app = FastAPI(title="Interview Copilot API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def ensure_initialized() -> None:
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        crud.seed_questions(db)
    finally:
        db.close()


def serialize_question(question: models.Question) -> schemas.QuestionResponse:
    return schemas.QuestionResponse(
        id=question.id,
        question=question.question,
        category=question.category,
        difficulty=question.difficulty,
        short_answer=question.short_answer,
        medium_answer=question.medium_answer,
        deep_answer=question.deep_answer,
        follow_up_questions=json.loads(question.follow_up_questions or "[]"),
        keywords=json.loads(question.keywords or "[]"),
        topic=question.topic,
        embedding_hint=question.embedding_hint,
        usage_count=question.usage_count,
        last_confidence=question.last_confidence,
    )


@app.on_event("startup")
def startup() -> None:
    ensure_initialized()


@app.get("/health")
def health() -> Dict[str, str]:
    ensure_initialized()
    return {"status": "ok"}


@app.get("/questions", response_model=List[schemas.QuestionResponse])
def get_questions(db: Session = Depends(get_db)) -> List[schemas.QuestionResponse]:
    ensure_initialized()
    return [serialize_question(question) for question in crud.list_questions(db)]


@app.post("/questions", response_model=schemas.QuestionResponse, status_code=201)
def create_question(payload: schemas.QuestionCreate, db: Session = Depends(get_db)) -> schemas.QuestionResponse:
    ensure_initialized()
    return serialize_question(crud.create_question(db, payload))


@app.put("/questions/{question_id}", response_model=schemas.QuestionResponse)
def update_question(
    question_id: int, payload: schemas.QuestionUpdate, db: Session = Depends(get_db)
) -> schemas.QuestionResponse:
    ensure_initialized()
    question = crud.get_question(db, question_id)
    if not question:
        raise HTTPException(status_code=404, detail="Question not found")
    return serialize_question(crud.update_question(db, question, payload))


@app.delete("/questions/{question_id}")
def delete_question(question_id: int, db: Session = Depends(get_db)) -> Dict[str, bool]:
    ensure_initialized()
    question = crud.get_question(db, question_id)
    if not question:
        raise HTTPException(status_code=404, detail="Question not found")
    crud.delete_question(db, question)
    return {"success": True}


@app.post("/ask", response_model=schemas.AskResponse)
def ask(payload: schemas.AskRequest, db: Session = Depends(get_db)) -> schemas.AskResponse:
    ensure_initialized()
    questions = crud.list_questions(db)
    if not questions:
        raise HTTPException(status_code=404, detail="No questions available")

    ranked = rank_questions(payload.query, questions)
    best = ranked[0]
    question = best.question
    question.usage_count += 1
    question.last_confidence = best.confidence
    db.commit()

    suggestions = []
    if best.confidence < LOW_CONFIDENCE_THRESHOLD:
        for candidate in ranked[:3]:
            suggestions.append(
                schemas.Suggestion(
                    id=candidate.question.id,
                    question=candidate.question.question,
                    category=candidate.question.category,
                    confidence=candidate.confidence,
                )
            )

    return schemas.AskResponse(
        matched_question=question.question,
        category=question.category,
        confidence=best.confidence,
        short_answer=question.short_answer,
        medium_answer=question.medium_answer,
        deep_answer=question.deep_answer,
        follow_up_questions=json.loads(question.follow_up_questions or "[]"),
        suggestions=suggestions,
    )
