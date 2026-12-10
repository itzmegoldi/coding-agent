from typing import Literal

from pydantic import BaseModel, Field


class AcceptanceCriterion(BaseModel):
    description: str
    verification_method: str | None = None


class ExtractedRequirement(BaseModel):
    title: str
    description: str
    category: Literal[
        "functional",
        "non_functional",
        "technical",
        "business",
    ]
    priority: Literal["low", "medium", "high", "critical"] = "medium"
    acceptance_criteria: list[AcceptanceCriterion] = Field(default_factory=list)


class RequirementGap(BaseModel):
    gap_type: Literal[
        "ambiguity",
        "missing_information",
        "conflict",
    ]
    description: str
    impact: str
    question: str
    suggested_answers: list[str] = Field(default_factory=list)
    severity: Literal[
        "low",
        "medium",
        "high",
        "critical",
    ] = "medium"


class RequirementAnalysisResult(BaseModel):
    summary: str
    requirements: list[ExtractedRequirement] = Field(default_factory=list)
    gaps: list[RequirementGap] = Field(default_factory=list)
