from pydantic import BaseModel
from datetime import datetime
from typing import Optional

class ExtractedEntityBase(BaseModel):
    entity_type: str
    entity_value: str
    context_snippet: Optional[str] = None
    timestamp: Optional[datetime] = None

class ExtractedEntityCreate(ExtractedEntityBase):
    document_id: int

class ExtractedEntity(ExtractedEntityBase):
    id: int
    document_id: int
    created_at: datetime

    class Config:
        from_attributes = True
