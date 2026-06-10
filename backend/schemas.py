from __future__ import annotations

from datetime import datetime
from typing import List, Literal, Optional

from pydantic import BaseModel, Field


class AskRequest(BaseModel):
    query: str = Field(..., min_length=1)


class QuestionAnswerBase(BaseModel):
    question: str = Field(..., min_length=1)
    category: str = 'General'
    keywords: List[str] = Field(default_factory=list)
    short_answer: str = ''
    medium_answer: str = ''
    deep_answer: str = ''
    answer: str = Field(..., min_length=1)
    follow_up_questions: List[str] = Field(default_factory=list)
    source: str = 'db'


class QuestionAnswerCreate(QuestionAnswerBase):
    pass


class QuestionAnswerUpdate(BaseModel):
    question: Optional[str] = None
    category: Optional[str] = None
    keywords: Optional[List[str]] = None
    short_answer: Optional[str] = None
    medium_answer: Optional[str] = None
    deep_answer: Optional[str] = None
    answer: Optional[str] = None
    follow_up_questions: Optional[List[str]] = None
    source: Optional[str] = None


class QuestionAnswerOut(QuestionAnswerBase):
    id: int
    normalized_question: str
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class AskResponse(BaseModel):
    answer: str
    matched_question: Optional[str]
    confidence: float
    source: Literal['db', 'gemini']
    category: str
    short_answer: str
    medium_answer: str
    deep_answer: str
    follow_up_questions: List[str]


class HealthResponse(BaseModel):
    status: str
    database: str
