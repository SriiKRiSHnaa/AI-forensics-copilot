from sqlalchemy import Column, Integer, String, Text, Boolean, Float, DateTime
from datetime import datetime
from app.core.db import Base

class ThreatIntelCache(Base):
    __tablename__ = "threat_intel_cache"

    id = Column(Integer, primary_key=True, index=True)
    indicator = Column(String, nullable=False, index=True)
    entity_type = Column(String, nullable=False, index=True)
    reputation_score = Column(Float, default=0.0)
    is_malicious = Column(Boolean, default=False)
    threat_category = Column(String, nullable=True)
    raw_data = Column(Text, nullable=True) # JSON representation of provider response
    created_at = Column(DateTime, default=datetime.utcnow)
