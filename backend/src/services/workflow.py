from typing import Any

from langchain_core.language_models import BaseChatModel
from langgraph.checkpoint.base import BaseCheckpointSaver

from src.pkg.db import IHandler
from src.workflow.graph import create_workflow_graph
from src.workflow.state import AgentifyState
from src.services.requirement import RequirementService
from src.workflow.schemas.requirement import RequirementAnalysisResult


class WorkflowService:

    def __init__(
        self,
        db_handler: IHandler,
        llm: BaseChatModel,
        requirement_service: RequirementService,
    ) -> None:
        self.db_handler = db_handler
        self.llm = llm
        self.requirement_service = requirement_service
        self._graph = None

    async def execute_requirement_analysis(
        self,
        workflow_run_id: str,
        initial_state: AgentifyState,
    ) -> dict[str, Any]:
        if not workflow_run_id or not workflow_run_id.strip():
            raise ValueError("workflow_run_id is required")

        process_id = initial_state.get("process_id")

        if not process_id:
            raise ValueError("process_id is required")

        checkpointer: BaseCheckpointSaver = await self.db_handler.get_checkpointer()

        if self._graph is None:
            self._graph = create_workflow_graph(
                llm=self.llm,
                checkpointer=checkpointer,
            )

        graph_config = {
            "configurable": {
                "thread_id": workflow_run_id,
            }
        }

        result = await self._graph.ainvoke(
            initial_state,
            config=graph_config,  # type: ignore
        )

        analysis = RequirementAnalysisResult.model_validate(
            {
                "summary": result.get("analysis_summary", ""),
                "requirements": result.get("extracted_requirements", []),
                "gaps": result.get("requirement_gaps", []),
            }
        )

        persisted_requirements, persisted_gaps = (
            await self.requirement_service.persist_analysis_result(
                process_id=process_id,
                workflow_run_id=workflow_run_id,
                analysis=analysis,
                source_input_ids=result.get("input_ids", []),
            )
        )

        result["persisted_requirements"] = [
            item.model_dump(mode="json") for item in persisted_requirements
        ]

        result["persisted_gaps"] = [
            item.model_dump(mode="json") for item in persisted_gaps
        ]

        return result
