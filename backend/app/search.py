from __future__ import annotations

import json
import re
from dataclasses import dataclass

from rapidfuzz import fuzz

from .models import Question


LOW_CONFIDENCE_THRESHOLD = 0.55


def normalize_text(value: str) -> str:
    lowered = value.casefold()
    lowered = re.sub(r"[^a-z0-9\s]", " ", lowered)
    lowered = re.sub(r"\s+", " ", lowered).strip()
    return lowered


def tokenize(value: str) -> list[str]:
    return [token for token in normalize_text(value).split(" ") if token]


@dataclass
class RankedQuestion:
    question: Question
    confidence: float
    exact_match: bool


def compute_keyword_score(query_tokens: set[str], keywords: list[str], question_text: str) -> float:
    if not query_tokens:
        return 0.0

    keyword_tokens = set()
    for keyword in keywords:
        keyword_tokens.update(tokenize(keyword))
    keyword_tokens.update(tokenize(question_text))

    overlap = query_tokens & keyword_tokens
    return len(overlap) / max(len(query_tokens), 1)


def rank_questions(query: str, questions: list[Question]) -> list[RankedQuestion]:
    normalized_query = normalize_text(query)
    query_tokens = set(tokenize(query))
    ranked: list[RankedQuestion] = []

    for item in questions:
        normalized_question = normalize_text(item.question)
        exact_match = normalized_query == normalized_question
        keywords = json.loads(item.keywords or "[]")
        keyword_score = compute_keyword_score(query_tokens, keywords, item.question)
        fuzzy_question = fuzz.token_set_ratio(normalized_query, normalized_question) / 100
        fuzzy_answer = fuzz.partial_ratio(normalized_query, normalize_text(item.short_answer)) / 100
        fuzzy_score = max(fuzzy_question, fuzzy_answer * 0.7)

        confidence = max(
            1.0 if exact_match else 0.0,
            min(0.98, keyword_score * 0.55 + fuzzy_score * 0.45),
        )

        ranked.append(
            RankedQuestion(
                question=item,
                confidence=round(confidence, 4),
                exact_match=exact_match,
            )
        )

    ranked.sort(key=lambda item: (item.exact_match, item.confidence, item.question.usage_count), reverse=True)
    return ranked
