from enum import Enum
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


class RequirementType(str, Enum):
    FUNCTIONAL = "functional"
    NON_FUNCTIONAL = "non_functional"
    BUSINESS_RULE = "business_rule"
    CONSTRAINT = "constraint"


class RequirementPriority(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class RequirementStatus(str, Enum):
    DRAFT = "draft"
    NEEDS_CLARIFICATION = "needs_clarification"
    CONFIRMED = "confirmed"
    APPROVED = "approved"
    REJECTED = "rejected"
    DEFERRED = "deferred"


class RequirementGapType(str, Enum):
    AMBIGUITY = "ambiguity"
    MISSING_INFORMATION = "missing_information"
    CONFLICT = "conflict"


class RequirementGapSeverity(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class RequirementGapStatus(str, Enum):
    OPEN = "open"
    RESOLVED = "resolved"
    WAIVED = "waived"


class RequirementCreateDTO(BaseModel):
    requirement_key: str = Field(min_length=1, max_length=50)
    title: str = Field(min_length=1, max_length=255)
    description: str = Field(min_length=1)
    requirement_type: RequirementType
    priority: RequirementPriority = RequirementPriority.MEDIUM
    acceptance_criteria: list[str] = Field(default_factory=list)
    source_input_ids: list[str] = Field(default_factory=list)


class RequirementRevisionCreateDTO(BaseModel):
    title: str = Field(min_length=1, max_length=255)
    description: str = Field(min_length=1)
    acceptance_criteria: list[str] = Field(default_factory=list)
    source_input_ids: list[str] = Field(default_factory=list)
    change_summary: Optional[str] = None


class RequirementResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    process_id: str
    requirement_key: str
    title: str
    description: str
    requirement_type: RequirementType
    priority: RequirementPriority
    status: RequirementStatus
    current_version: int
    created_at: int
    updated_at: int


class RequirementVersionResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    requirement_id: str
    version: int
    title: str
    description: str
    acceptance_criteria: list[str]
    source_input_ids: list[str]
    change_summary: Optional[str] = None
    created_by: Optional[str] = None
    created_at: int


class RequirementDetailResponseDTO(RequirementResponseDTO):
    versions: list[RequirementVersionResponseDTO] = Field(default_factory=list)


class RequirementListResponseDTO(BaseModel):
    items: list[RequirementResponseDTO]
    total: int
    limit: int
    offset: int


class RequirementGapCreateDTO(BaseModel):
    requirement_id: Optional[str] = None
    gap_type: RequirementGapType
    description: str = Field(min_length=1)
    impact: str = Field(min_length=1)
    question: str = Field(min_length=1)
    suggested_answers: list[str] = Field(default_factory=list)
    severity: RequirementGapSeverity = RequirementGapSeverity.MEDIUM


class RequirementGapResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    process_id: str
    requirement_id: Optional[str] = None
    gap_type: RequirementGapType
    description: str
    impact: str
    question: str
    suggested_answers: list[str]
    severity: RequirementGapSeverity
    status: RequirementGapStatus
    resolution: Optional[str] = None
    created_at: int
    updated_at: int


class RequirementStatusUpdateDTO(BaseModel):
    status: RequirementStatus


class RequirementGapResolveDTO(BaseModel):
    resolution: str = Field(min_length=1)
    status: RequirementGapStatus = RequirementGapStatus.RESOLVED
