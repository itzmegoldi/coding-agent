from langgraph.graph import END, START, StateGraph
from langgraph.checkpoint.base import BaseCheckpointSaver

from langchain_core.language_models import BaseChatModel

from src.prompts.loader import PromptLoader
from src.workflow.nodes.requirement_analysis import (
    create_requirement_analysis_node,
)
from src.workflow.state import AgentifyState


def create_workflow_graph(
    llm: BaseChatModel,
    checkpointer: BaseCheckpointSaver,
    prompt_loader: PromptLoader | None = None,
):
    """
    Creates and compiles the Agentify workflow graph.
    """

    workflow = StateGraph(AgentifyState)

    requirement_analysis_node = create_requirement_analysis_node(
        llm=llm,
        prompt_loader=prompt_loader,
    )

    workflow.add_node(
        "requirement_analysis",
        requirement_analysis_node,
    )

    workflow.add_edge(START, "requirement_analysis")
    workflow.add_edge("requirement_analysis", END)

    return workflow.compile(checkpointer=checkpointer)
