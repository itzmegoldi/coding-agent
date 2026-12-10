from typing import TypedDict

from src.workflow.schemas.requirement import (
    ExtractedRequirement,
    RequirementGap,
)


class AgentifyState(TypedDict, total=False):

    # Process context
    process_id: str
    process_type: str

    # Input context
    prompt: str
    input_ids: list[str]
    input_documents: list[dict]

    # Requirement analysis
    analysis_summary: str
    extracted_requirements: list[dict]
    requirement_gaps: list[dict]

    # Clarification
    clarification_questions: list[dict]
    clarification_answers: list[dict]
    clarification_required: bool

    # Intermediate requirements
    intermediate_requirements: list[dict]

    # Planning
    service_discovery: dict
    service_plan: dict

    # Build
    workspace_id: str
    build_result: dict

    # Workflow control
    current_stage: str
    status: str
    error: str | None
