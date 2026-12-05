
from enum import Enum
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


class ProcessType(str, Enum):
    GREENFIELD = "greenfield"
    EXISTING_REPOSITORY = "existing_repository"


class ProcessStatus(str, Enum):
    DRAFT = "draft"
    ANALYZING = "analyzing"
    CLARIFICATION_REQUIRED = "clarification_required"
    READY_FOR_DISCOVERY = "ready_for_discovery"
    DISCOVERING = "discovering"
    PLANNING = "planning"
    BUILDING = "building"
    COMPLETED = "completed"
    FAILED = "failed"


class ProcessCreateDTO(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    description: Optional[str] = None
    process_type: ProcessType


class ProcessResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    description: Optional[str]
    process_type: ProcessType
    status: ProcessStatus
    created_at: int
    updated_at: int
