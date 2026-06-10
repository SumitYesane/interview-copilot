from __future__ import annotations

import json

from sqlalchemy.orm import Session

from . import models, schemas
from .seed_data import SEED_QUESTIONS


def seed_questions(db: Session) -> None:
    if db.query(models.Question).count() > 0:
        return

    for item in SEED_QUESTIONS:
        db.add(
            models.Question(
                question=item["question"],
                category=item["category"],
                difficulty=item["difficulty"],
                short_answer=item["short_answer"],
                medium_answer=item["medium_answer"],
                deep_answer=item["deep_answer"],
                follow_up_questions=json.dumps(item["follow_up_questions"]),
                keywords=json.dumps(item["keywords"]),
                topic=item.get("topic"),
                embedding_hint=item.get("embedding_hint"),
            )
        )
    db.commit()


def list_questions(db: Session) -> list[models.Question]:
    return db.query(models.Question).order_by(models.Question.category.asc(), models.Question.id.asc()).all()


def create_question(db: Session, payload: schemas.QuestionCreate) -> models.Question:
    question = models.Question(
        question=payload.question,
        category=payload.category,
        difficulty=payload.difficulty,
        short_answer=payload.short_answer,
        medium_answer=payload.medium_answer,
        deep_answer=payload.deep_answer,
        follow_up_questions=json.dumps(payload.follow_up_questions),
        keywords=json.dumps(payload.keywords),
        topic=payload.topic,
        embedding_hint=payload.embedding_hint,
    )
    db.add(question)
    db.commit()
    db.refresh(question)
    return question


def get_question(db: Session, question_id: int) -> models.Question | None:
    return db.query(models.Question).filter(models.Question.id == question_id).first()


def update_question(db: Session, question: models.Question, payload: schemas.QuestionUpdate) -> models.Question:
    data = payload.model_dump(exclude_unset=True)
    for field, value in data.items():
        if field in {"follow_up_questions", "keywords"}:
            setattr(question, field, json.dumps(value))
        else:
            setattr(question, field, value)
    db.commit()
    db.refresh(question)
    return question


def delete_question(db: Session, question: models.Question) -> None:
    db.delete(question)
    db.commit()
