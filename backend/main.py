from __future__ import annotations

import json
from typing import List, Optional, Union

from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session

from backend.database import get_db, init_db
from backend.gemini_service import call_gemini
from backend.models import QuestionAnswer
from backend.schemas import AskRequest, AskResponse, HealthResponse, QuestionAnswerCreate, QuestionAnswerOut, QuestionAnswerUpdate
from backend.search_service import find_best_match, normalize_text


MATCH_THRESHOLD = 0.75

app = FastAPI(title='Interview Copilot Q&A Backend')

app.add_middleware(
    CORSMiddleware,
    allow_origins=['*'],
    allow_credentials=True,
    allow_methods=['*'],
    allow_headers=['*'],
)


@app.on_event('startup')
def on_startup():
    init_db()


def _json_list(value: Optional[Union[str, List[str]]]) -> List[str]:
    if value is None:
        return []
    if isinstance(value, list):
        return value
    try:
        loaded = json.loads(value)
        return loaded if isinstance(loaded, list) else []
    except json.JSONDecodeError:
        return [part.strip() for part in value.split(',') if part.strip()]


def _serialize_qa(qa: QuestionAnswer) -> QuestionAnswerOut:
    return QuestionAnswerOut(
        id=qa.id,
        question=qa.question,
        normalized_question=qa.normalized_question,
        category=qa.category,
        keywords=_json_list(qa.keywords),
        short_answer=qa.short_answer,
        medium_answer=qa.medium_answer,
        deep_answer=qa.deep_answer,
        answer=qa.answer,
        follow_up_questions=_json_list(qa.follow_up_questions),
        source=qa.source,
        created_at=qa.created_at,
        updated_at=qa.updated_at,
    )


def _create_qa(db: Session, payload: QuestionAnswerCreate, source: Optional[str] = None) -> QuestionAnswer:
    qa = QuestionAnswer(
        question=payload.question.strip(),
        normalized_question=normalize_text(payload.question),
        category=payload.category.strip() or 'General',
        keywords=json.dumps(payload.keywords),
        short_answer=payload.short_answer,
        medium_answer=payload.medium_answer,
        deep_answer=payload.deep_answer,
        answer=payload.answer,
        follow_up_questions=json.dumps(payload.follow_up_questions),
        source=source or payload.source,
    )
    db.add(qa)
    db.commit()
    db.refresh(qa)
    return qa


@app.get('/health', response_model=HealthResponse)
def health():
    return HealthResponse(status='ok', database='sqlite')


@app.post('/ask', response_model=AskResponse)
async def ask(request: AskRequest, db: Session = Depends(get_db)):
    query = request.query.strip()
    all_questions = db.query(QuestionAnswer).all()
    match, confidence = find_best_match(query, all_questions, MATCH_THRESHOLD)

    if match:
        return AskResponse(
            answer=match.answer,
            matched_question=match.question,
            confidence=confidence,
            source='db',
            category=match.category,
            short_answer=match.short_answer,
            medium_answer=match.medium_answer,
            deep_answer=match.deep_answer,
            follow_up_questions=_json_list(match.follow_up_questions),
        )

    gemini_answer = await call_gemini(query)
    fallback = QuestionAnswerCreate(
        question=query,
        category='Gemini Fallback',
        keywords=[],
        short_answer=gemini_answer,
        medium_answer=gemini_answer,
        deep_answer=gemini_answer,
        answer=gemini_answer,
        follow_up_questions=[],
        source='gemini',
    )
    saved = _create_qa(db, fallback, source='gemini')

    return AskResponse(
        answer=saved.answer,
        matched_question=saved.question,
        confidence=confidence,
        source='gemini',
        category=saved.category,
        short_answer=saved.short_answer,
        medium_answer=saved.medium_answer,
        deep_answer=saved.deep_answer,
        follow_up_questions=[],
    )


@app.get('/questions', response_model=List[QuestionAnswerOut])
def get_questions(db: Session = Depends(get_db)):
    return [_serialize_qa(qa) for qa in db.query(QuestionAnswer).order_by(QuestionAnswer.id).all()]


@app.post('/questions', response_model=QuestionAnswerOut)
def add_question(payload: QuestionAnswerCreate, db: Session = Depends(get_db)):
    return _serialize_qa(_create_qa(db, payload))


@app.put('/questions/{question_id}', response_model=QuestionAnswerOut)
def update_question(question_id: int, payload: QuestionAnswerUpdate, db: Session = Depends(get_db)):
    qa = db.query(QuestionAnswer).filter(QuestionAnswer.id == question_id).first()
    if not qa:
        raise HTTPException(status_code=404, detail='Question not found')

    updates = payload.model_dump(exclude_unset=True)
    for key, value in updates.items():
        if key == 'question' and value is not None:
            qa.question = value.strip()
            qa.normalized_question = normalize_text(value)
        elif key in {'keywords', 'follow_up_questions'} and value is not None:
            setattr(qa, key, json.dumps(value))
        elif value is not None:
            setattr(qa, key, value)

    db.commit()
    db.refresh(qa)
    return _serialize_qa(qa)


@app.delete('/questions/{question_id}')
def delete_question(question_id: int, db: Session = Depends(get_db)):
    qa = db.query(QuestionAnswer).filter(QuestionAnswer.id == question_id).first()
    if not qa:
        raise HTTPException(status_code=404, detail='Question not found')

    db.delete(qa)
    db.commit()
    return {'success': True}
