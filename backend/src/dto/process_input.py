from enum import Enum
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


class ProcessInputType(str, Enum):
    PROMPT = "prompt"
    DOCUMENT = "document"


class ProcessInputStatus(str, Enum):
    PENDING = "pending"
    READY = "ready"
    FAILED = "failed"


class ProcessPromptCreateDTO(BaseModel):
    content: str = Field(min_length=1)


class ProcessInputResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    process_id: str
    input_type: ProcessInputType
    content: Optional[str] = None
    filename: Optional[str] = None
    content_type: Optional[str] = None
    file_size: Optional[int] = None
    checksum: Optional[str] = None
    status: ProcessInputStatus
    created_at: int
    updated_at: int
