import pytest

from src.workflow.graph import create_workflow_graph
from src.workflow.schemas.requirement import RequirementAnalysisResult
from langgraph.checkpoint.memory import InMemorySaver


class FakeStructuredLLM:

    def with_structured_output(self, schema):
        assert schema == RequirementAnalysisResult
        return self

    async def ainvoke(self, messages):
        return RequirementAnalysisResult(
            summary="Test application",
            requirements=[],
            gaps=[],
        )


class FakePromptLoader:

    def load(self, template_name):
        assert template_name == "requirement_analysis"
        return "Analyze the application requirements."


@pytest.mark.asyncio
async def test_workflow_graph_executes_requirement_analysis():
    graph = create_workflow_graph(
        llm=FakeStructuredLLM(),  # type: ignore
        checkpointer=InMemorySaver(),
        prompt_loader=FakePromptLoader(),  # type: ignore
    )

    result = await graph.ainvoke(
        {
            "process_id": "process-123",
            "process_type": "greenfield",
            "prompt": "Build a test application.",
        },
        config={
            "configurable": {
                "thread_id": "workflow-test-123",
            }
        },
    )

    assert result["analysis_summary"] == "Test application"
    assert result["extracted_requirements"] == []
    assert result["requirement_gaps"] == []
    assert result["current_stage"] == "requirement_analysis"
    assert result["status"] == "in_progress"
