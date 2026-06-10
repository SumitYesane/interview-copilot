from backend.database import SessionLocal, init_db
from backend.main import _create_qa
from backend.models import QuestionAnswer
from backend.schemas import QuestionAnswerCreate
from backend.search_service import normalize_text


SAMPLES = [
    {
        'question': 'Walk me through your RAG project',
        'category': 'Projects',
        'keywords': ['rag', 'retrieval', 'embeddings', 'vector database', 'llm'],
        'answer': 'I built a RAG system that ingests documents, chunks them, creates embeddings, retrieves the most relevant context, and sends that context to the LLM so answers are grounded in source material.',
    },
    {
        'question': 'Explain your AI data validation engine',
        'category': 'Projects',
        'keywords': ['ai validation', 'data quality', 'rules', 'anomaly detection'],
        'answer': 'I built an AI-assisted validation engine that combines deterministic rules with model-based checks to catch schema issues, missing values, outliers, and business-rule violations before data reaches downstream systems.',
    },
    {
        'question': 'How did you improve API performance by 30-40%',
        'category': 'Performance',
        'keywords': ['api performance', 'latency', 'caching', 'optimization'],
        'answer': 'I profiled the slow endpoints, reduced unnecessary database calls, added targeted caching, optimized serialization, and moved expensive work off the request path. Those changes reduced average response time by roughly 30-40%.',
    },
    {
        'question': 'How did you optimize SQL query from 60s to 12s',
        'category': 'Performance',
        'keywords': ['sql', 'query optimization', 'indexes', 'execution plan'],
        'answer': 'I reviewed the execution plan, found full table scans and inefficient joins, added the right composite indexes, reduced selected columns, and rewrote part of the query to filter earlier. That brought runtime down from about 60 seconds to 12 seconds.',
    },
    {
        'question': 'Explain async vs sync in FastAPI',
        'category': 'FastAPI',
        'keywords': ['fastapi', 'async', 'sync', 'event loop', 'io'],
        'answer': 'In FastAPI, async endpoints are best for I/O-bound work because they can release the event loop while waiting on network or database calls. Sync endpoints run in a threadpool and are fine for blocking libraries, but heavy CPU work should be moved to workers.',
    },
    {
        'question': 'Tell me about yourself',
        'category': 'Behavioral',
        'keywords': ['introduction', 'about yourself', 'background'],
        'answer': 'I am a backend-focused developer who enjoys building reliable APIs, data pipelines, and AI-enabled tools. I like taking ambiguous product problems, breaking them into practical systems, and improving performance and maintainability over time.',
    },
    {
        'question': 'Why are you looking for a change',
        'category': 'Behavioral',
        'keywords': ['change', 'motivation', 'career'],
        'answer': 'I am looking for a role where I can work on deeper backend and AI engineering problems, take more ownership, and contribute to systems that are used at meaningful scale.',
    },
    {
        'question': 'Explain JWT, refresh token rotation, and RBAC',
        'category': 'Security',
        'keywords': ['jwt', 'refresh token', 'rotation', 'rbac', 'auth'],
        'answer': 'JWTs are signed tokens used to carry identity and claims. Refresh token rotation issues a new refresh token whenever one is used, which limits replay risk. RBAC maps users to roles and permissions so authorization decisions are consistent and auditable.',
    },
]


def main():
    init_db()
    db = SessionLocal()
    try:
        existing = {row.normalized_question for row in db.query(QuestionAnswer).all()}
        inserted = 0
        for sample in SAMPLES:
            payload = QuestionAnswerCreate(
                question=sample['question'],
                category=sample['category'],
                keywords=sample['keywords'],
                short_answer=sample['answer'],
                medium_answer=sample['answer'],
                deep_answer=sample['answer'],
                answer=sample['answer'],
                follow_up_questions=[],
                source='db',
            )
            if normalize_text(payload.question) in existing:
                continue
            _create_qa(db, payload)
            existing.add(normalize_text(payload.question))
            inserted += 1
        print(f'Seed complete. Inserted {inserted} records.')
    finally:
        db.close()


if __name__ == '__main__':
    main()
