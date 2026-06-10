from datetime import datetime

from sqlalchemy import Column, DateTime, Integer, String, Text

from backend.database import Base


class QuestionAnswer(Base):
    __tablename__ = 'question_answers'

    id = Column(Integer, primary_key=True, index=True)
    question = Column(Text, nullable=False)
    normalized_question = Column(Text, nullable=False, index=True)
    category = Column(String(255), nullable=False, default='General')
    keywords = Column(Text, nullable=False, default='')
    short_answer = Column(Text, nullable=False, default='')
    medium_answer = Column(Text, nullable=False, default='')
    deep_answer = Column(Text, nullable=False, default='')
    answer = Column(Text, nullable=False)
    follow_up_questions = Column(Text, nullable=False, default='[]')
    source = Column(String(50), nullable=False, default='db')
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    updated_at = Column(DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)
