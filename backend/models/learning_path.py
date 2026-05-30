from sqlalchemy import Column, Integer, String, DateTime, JSON
from core.database import Base
from datetime import datetime


class LearningPath(Base):
    __tablename__ = "learning_paths"

    id = Column(Integer, primary_key=True)
    user_id = Column(String, index=True)
    steps = Column(JSON)
    status = Column(String, default="active")
    created_at = Column(DateTime, default=datetime.utcnow)
