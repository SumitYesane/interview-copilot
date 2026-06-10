from __future__ import annotations

from typing import List, Literal, Optional

from pydantic import BaseModel, Field


Difficulty = Literal["easy", "medium", "hard"]


class QuestionBase(BaseModel):
    question: str = Field(min_length=5, max_length=255)
    category: str = Field(min_length=2, max_length=50)
    difficulty: Difficulty = "medium"
    short_answer: str = Field(min_length=10)
    medium_answer: str = Field(min_length=20)
    deep_answer: str = Field(min_length=20)
    follow_up_questions: List[str] = Field(default_factory=list)
    keywords: List[str] = Field(default_factory=list)
    topic: Optional[str] = None
    embedding_hint: Optional[str] = None


class QuestionCreate(QuestionBase):
    pass


class QuestionUpdate(BaseModel):
    question: Optional[str] = Field(default=None, min_length=5, max_length=255)
    category: Optional[str] = Field(default=None, min_length=2, max_length=50)
    difficulty: Optional[Difficulty] = None
    short_answer: Optional[str] = Field(default=None, min_length=10)
    medium_answer: Optional[str] = Field(default=None, min_length=20)
    deep_answer: Optional[str] = Field(default=None, min_length=20)
    follow_up_questions: Optional[List[str]] = None
    keywords: Optional[List[str]] = None
    topic: Optional[str] = None
    embedding_hint: Optional[str] = None


class QuestionResponse(QuestionBase):
    id: int
    usage_count: int
    last_confidence: Optional[float] = None

    model_config = {"from_attributes": True}


class AskRequest(BaseModel):
    query: str = Field(min_length=2, max_length=255)


class Suggestion(BaseModel):
    id: int
    question: str
    category: str
    confidence: float


class AskResponse(BaseModel):
    matched_question: str
    category: str
    confidence: float
    short_answer: str
    medium_answer: str
    deep_answer: str
    follow_up_questions: List[str]
    suggestions: List[Suggestion] = Field(default_factory=list)
