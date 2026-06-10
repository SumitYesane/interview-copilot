from sqlalchemy import Column, Float, Integer, String, Text

from .database import Base


class Question(Base):
    __tablename__ = "questions"

    id = Column(Integer, primary_key=True, index=True)
    question = Column(String(255), nullable=False, unique=True, index=True)
    category = Column(String(50), nullable=False, index=True)
    difficulty = Column(String(20), nullable=False, default="medium")
    short_answer = Column(Text, nullable=False)
    medium_answer = Column(Text, nullable=False)
    deep_answer = Column(Text, nullable=False)
    follow_up_questions = Column(Text, nullable=False, default="[]")
    keywords = Column(Text, nullable=False, default="[]")
    topic = Column(String(100), nullable=True)
    embedding_hint = Column(String(255), nullable=True)
    usage_count = Column(Integer, nullable=False, default=0)
    last_confidence = Column(Float, nullable=True)
