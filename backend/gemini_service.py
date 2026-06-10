import os

import httpx
from dotenv import load_dotenv


load_dotenv()

GEMINI_MODEL = os.getenv('GEMINI_MODEL', 'gemini-1.5-flash')
GEMINI_ENDPOINT = f'https://generativelanguage.googleapis.com/v1beta/models/{GEMINI_MODEL}:generateContent'


async def call_gemini(query: str) -> str:
    api_key = os.getenv('GEMINI_API_KEY')
    if not api_key:
        return 'I could not find a stored answer, and GEMINI_API_KEY is not configured on the backend.'

    payload = {
        'contents': [
            {
                'role': 'user',
                'parts': [
                    {
                        'text': (
                            'Answer this interview question clearly and concisely. '
                            'Prefer a practical, first-person answer when appropriate.\n\n'
                            f'Question: {query}'
                        )
                    }
                ],
            }
        ],
        'generationConfig': {
            'temperature': 0.4,
            'maxOutputTokens': 900,
        },
    }

    try:
        async with httpx.AsyncClient(timeout=20) as client:
            response = await client.post(GEMINI_ENDPOINT, params={'key': api_key}, json=payload)
            response.raise_for_status()
            data = response.json()

        candidates = data.get('candidates') or []
        parts = candidates[0].get('content', {}).get('parts', []) if candidates else []
        text = ''.join(part.get('text', '') for part in parts).strip()
        return text or 'Gemini returned an empty response.'
    except Exception as exc:
        return f'I could not find a stored answer, and Gemini fallback failed: {exc}'
