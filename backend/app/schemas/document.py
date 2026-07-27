from pydantic import BaseModel
from datetime import datetime
from typing import Optional

class DocumentBase(BaseModel):
    filename: str
    file_type: Optional[str] = None
    file_size: Optional[int] = None

class DocumentCreate(DocumentBase):
    case_id: int
    file_path: str

class Document(DocumentBase):
    id: int
    case_id: int
    created_at: datetime

    class Config:
        from_attributes = True
