import pytest

from src.workflow.nodes.requirement_analysis import (
    create_requirement_analysis_node,
)
from src.workflow.schemas.requirement import (
    RequirementAnalysisResult,
    ExtractedRequirement,
    RequirementGap,
)


class FakeStructuredLLM:

    def __init__(self, result):
        self.result = result

    def with_structured_output(self, schema):
        assert schema == RequirementAnalysisResult
        return self

    async def ainvoke(self, messages):
        assert len(messages) == 2
        return self.result


class FakePromptLoader:

    def load(self, template_name):
        assert template_name == "requirement_analysis"
        return "Analyze the application requirements."


@pytest.mark.asyncio
async def test_requirement_analysis_node():
    result = RequirementAnalysisResult(
        summary="Hospital management application",
        requirements=[
            ExtractedRequirement(
                title="User authentication",
                description="Users must log in securely.",
                category="functional",
            )
        ],
        gaps=[
            RequirementGap(
                gap_type="missing_information",
                description="Authentication method is unspecified.",
                impact="Security design cannot be finalized.",
                question="Which authentication method is required?",
                suggested_answers=["JWT", "OAuth2"],
            )
        ],
    )

    node = create_requirement_analysis_node(
        llm=FakeStructuredLLM(result),  # type: ignore
        prompt_loader=FakePromptLoader(),  # type: ignore
    )

    state = {
        "process_id": "process-123",
        "prompt": "Build a hospital management application.",
    }

    output = await node(state)

    assert output["analysis_summary"] == ("Hospital management application")
    assert len(output["extracted_requirements"]) == 1
    assert len(output["requirement_gaps"]) == 1
    assert output["status"] == "in_progress"


@pytest.mark.asyncio
async def test_requirement_analysis_requires_input():
    node = create_requirement_analysis_node(
        llm=FakeStructuredLLM(RequirementAnalysisResult(summary="")),  # type: ignore
        prompt_loader=FakePromptLoader(),  # type: ignore
    )

    with pytest.raises(ValueError, match="requires a prompt"):
        await node({"process_id": "process-123"})
