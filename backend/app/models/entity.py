from sqlalchemy import Column, Integer, String, Text, DateTime, ForeignKey
from sqlalchemy.orm import relationship
from datetime import datetime
from app.core.db import Base

class ExtractedEntity(Base):
    __tablename__ = "extracted_entities"

    id = Column(Integer, primary_key=True, index=True)
    document_id = Column(Integer, ForeignKey("documents.id", ondelete="CASCADE"), nullable=False)
    entity_type = Column(String, nullable=False, index=True) # e.g. "IP", "Domain", "Hash", "Email", "Person", "URL"
    entity_value = Column(String, nullable=False, index=True)
    context_snippet = Column(Text, nullable=True)
    timestamp = Column(DateTime, nullable=True, index=True) # timestamp extracted from the log line (if present)
    created_at = Column(DateTime, default=datetime.utcnow)

    # Relationships
    document = relationship("Document", back_populates="entities")
