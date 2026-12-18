from typing import Any

from langchain_core.language_models import BaseChatModel
from langgraph.checkpoint.base import BaseCheckpointSaver

from src.pkg.db import IHandler
from src.repositories.workflow_stage_execution import (
    WorkflowStageExecutionRepository,
)
from src.services.requirement import RequirementService
from src.workflow.graph import create_workflow_graph
from src.workflow.schemas.requirement import RequirementAnalysisResult
from src.workflow.state import AgentifyState


class WorkflowService:

    def __init__(
        self,
        db_handler: IHandler,
        llm: BaseChatModel,
        requirement_service: RequirementService,
        workflow_stage_execution_repository: WorkflowStageExecutionRepository,
    ) -> None:
        self.db_handler = db_handler
        self.llm = llm
        self.requirement_service = requirement_service
        self.workflow_stage_execution_repository = workflow_stage_execution_repository
        self._graph = None

    async def execute_requirement_analysis(
        self,
        workflow_run_id: str,
        initial_state: AgentifyState,
        stage_execution_id: str,
        lease_token: str,
        generation: int,
    ) -> dict[str, Any]:

        if not workflow_run_id or not workflow_run_id.strip():
            raise ValueError("workflow_run_id is required")

        if not stage_execution_id or not stage_execution_id.strip():
            raise ValueError("stage_execution_id is required")

        if not lease_token or not lease_token.strip():
            raise ValueError("lease_token is required")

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
            config=graph_config,  # type: ignore[arg-type]
        )

        # Verify that this worker still owns the stage lease.
        await self.workflow_stage_execution_repository.verify_lease(
            workflow_run_id=workflow_run_id,
            stage_execution_id=stage_execution_id,
            lease_token=lease_token,
            generation=generation,
        )

        analysis = RequirementAnalysisResult.model_validate(
            {
                "summary": result.get("analysis_summary", ""),
                "requirements": result.get("extracted_requirements", []),
                "gaps": result.get("requirement_gaps", []),
            }
        )

        # Verify ownership immediately before persistence as well.
        await self.workflow_stage_execution_repository.verify_lease(
            workflow_run_id=workflow_run_id,
            stage_execution_id=stage_execution_id,
            lease_token=lease_token,
            generation=generation,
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
