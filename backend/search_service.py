from __future__ import annotations

import re
import unicodedata
from typing import List, Union

from rapidfuzz import fuzz


STOPWORDS = {
    'a',
    'an',
    'and',
    'are',
    'by',
    'did',
    'for',
    'from',
    'how',
    'in',
    'is',
    'me',
    'of',
    'the',
    'through',
    'to',
    'vs',
    'walk',
    'what',
    'why',
    'you',
    'your',
}


def normalize_text(text: str) -> str:
    normalized = unicodedata.normalize('NFKD', text or '').encode('ascii', 'ignore').decode('ascii')
    normalized = normalized.lower()
    normalized = re.sub(r'[^a-z0-9\s]', ' ', normalized)
    normalized = re.sub(r'\s+', ' ', normalized).strip()
    return normalized


def _tokens(text: str) -> set[str]:
    return {token for token in normalize_text(text).split() if token and token not in STOPWORDS}


def calculate_keyword_score(query: str, keywords: Union[str, List[str]], candidate_question: str = '') -> float:
    query_tokens = _tokens(query)
    if not query_tokens:
        return 0.0

    if isinstance(keywords, str):
        keyword_text = keywords.replace(',', ' ')
    else:
        keyword_text = ' '.join(keywords)

    candidate_tokens = _tokens(f'{keyword_text} {candidate_question}')
    if not candidate_tokens:
        return 0.0

    overlap = query_tokens.intersection(candidate_tokens)
    return min(1.0, len(overlap) / max(1, len(query_tokens)))


def calculate_fuzzy_score(query: str, candidate_question: str) -> float:
    normalized_query = normalize_text(query)
    normalized_candidate = normalize_text(candidate_question)
    if not normalized_query or not normalized_candidate:
        return 0.0

    token_set = fuzz.token_set_ratio(normalized_query, normalized_candidate) / 100
    partial = fuzz.partial_ratio(normalized_query, normalized_candidate) / 100
    weighted = fuzz.WRatio(normalized_query, normalized_candidate) / 100
    return max(token_set, partial * 0.95, weighted)


def find_best_match(query: str, question_answers: list, threshold: float = 0.75):
    best_item = None
    best_confidence = 0.0

    for item in question_answers:
        fuzzy_score = calculate_fuzzy_score(query, item.question)
        keyword_score = calculate_keyword_score(query, item.keywords, item.question)
        confidence = (fuzzy_score * 0.72) + (keyword_score * 0.28)

        if confidence > best_confidence:
            best_confidence = confidence
            best_item = item

    if best_item is None:
        return None, 0.0

    return (best_item if best_confidence >= threshold else None), round(best_confidence, 4)
