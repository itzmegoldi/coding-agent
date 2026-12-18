import asyncio
from typing import Any

from src.repositories.workflow_stage_execution import (
    LeaseOwnershipError,
    WorkflowStageExecutionRepository,
)
from src.services.workflow import WorkflowService
from src.workflow.state import AgentifyState
from src.pkg import logging

logger = logging.get_logger(__name__)


class WorkflowExecutionService:

    def __init__(
        self,
        workflow_service: WorkflowService,
        workflow_stage_execution_repository: WorkflowStageExecutionRepository,
    ) -> None:
        self.workflow_service = workflow_service
        self.workflow_stage_execution_repository = workflow_stage_execution_repository

    async def execute_requirement_analysis(
        self,
        workflow_run_id: str,
        stage_execution_id: str,
        task_id: str,
        initial_state: AgentifyState,
        expected_generation: int,
        lease_seconds: int = 60,
        heartbeat_interval: int = 15,
    ) -> dict[str, Any]:

        if not workflow_run_id or not workflow_run_id.strip():
            raise ValueError("workflow_run_id is required")

        if not stage_execution_id or not stage_execution_id.strip():
            raise ValueError("stage_execution_id is required")

        if not task_id or not task_id.strip():
            raise ValueError("task_id is required")

        if lease_seconds <= 0:
            raise ValueError("lease_seconds must be greater than zero")

        if heartbeat_interval <= 0 or heartbeat_interval >= lease_seconds:
            raise ValueError(
                "heartbeat_interval must be greater than zero "
                "and less than lease_seconds"
            )

        if expected_generation < 0:
            raise ValueError("expected_generation must be non-negative")

        # 1. Acquire execution lease.
        lease = await self.workflow_stage_execution_repository.acquire_lease(
            workflow_run_id=workflow_run_id,
            stage_execution_id=stage_execution_id,
            task_id=task_id,
            expected_generation=expected_generation,
            lease_seconds=lease_seconds,
        )

        lease_token = str(lease["lease_token"])
        generation = int(lease["generation"])
        attempt = int(lease["attempt"])

        execution_identity = {
            "workflow_run_id": workflow_run_id,
            "stage_execution_id": stage_execution_id,
            "task_id": task_id,
            "lease_token": lease_token,
            "generation": generation,
            "attempt": attempt,
        }

        logger.info(
            "Acquired workflow stage lease: workflow_run_id=%s "
            "stage_execution_id=%s generation=%s",
            workflow_run_id,
            stage_execution_id,
            generation,
        )

        execution_task = asyncio.create_task(
            self.workflow_service.execute_requirement_analysis(
                workflow_run_id=workflow_run_id,
                initial_state=initial_state,
                stage_execution_id=stage_execution_id,
                lease_token=lease_token,
                generation=generation,
            )
        )

        heartbeat_task = asyncio.create_task(
            self._maintain_lease(
                workflow_run_id=workflow_run_id,
                stage_execution_id=stage_execution_id,
                lease_token=lease_token,
                generation=generation,
                lease_seconds=lease_seconds,
                heartbeat_interval=heartbeat_interval,
            )
        )

        try:
            # 2. Wait until workflow execution or heartbeat finishes.
            done, _ = await asyncio.wait(
                {execution_task, heartbeat_task},
                return_when=asyncio.FIRST_COMPLETED,
            )

            # A heartbeat failure means this worker has lost ownership.
            if heartbeat_task in done:
                await heartbeat_task

                raise RuntimeError("Workflow heartbeat stopped unexpectedly")

            # 3. Retrieve workflow result.
            result = await execution_task

            # 4. Stop heartbeat and ensure it did not fail concurrently.
            await self._stop_heartbeat(heartbeat_task)

            # 5. Complete stage using the same lease ownership.
            await self.workflow_stage_execution_repository.complete_stage(
                workflow_run_id=workflow_run_id,
                stage_execution_id=stage_execution_id,
                lease_token=lease_token,
                generation=generation,
            )

            logger.info(
                "Workflow stage completed: workflow_run_id=%s " "stage_execution_id=%s",
                workflow_run_id,
                stage_execution_id,
            )

            return result

        except BaseException as execution_error:
            # Stop both tasks if execution or heartbeat fails.
            setattr(
                execution_error,
                "workflow_execution_identity",
                execution_identity,
            )

            await self._cancel_tasks(
                execution_task,
                heartbeat_task,
            )

            raise

    async def fail_requirement_analysis(
        self,
        execution_identity: dict[str, Any],
        error: str,
    ) -> None:
        await self.workflow_stage_execution_repository.fail_running_stage(
            workflow_run_id=execution_identity["workflow_run_id"],
            stage_execution_id=execution_identity["stage_execution_id"],
            task_id=execution_identity["task_id"],
            lease_token=execution_identity["lease_token"],
            expected_attempt=execution_identity["attempt"],
            expected_generation=execution_identity["generation"],
            error=error,
        )

    async def release_requirement_analysis(
        self,
        execution_identity: dict[str, Any],
        initial_state: dict[str, Any],
        error: str,
    ) -> str:
        return await self.workflow_stage_execution_repository.release_lease_and_schedule_retry(
            workflow_run_id=execution_identity["workflow_run_id"],
            stage_execution_id=execution_identity["stage_execution_id"],
            lease_token=execution_identity["lease_token"],
            generation=execution_identity["generation"],
            initial_state=initial_state,
            error=error,
        )

    async def _maintain_lease(
        self,
        workflow_run_id: str,
        stage_execution_id: str,
        lease_token: str,
        generation: int,
        lease_seconds: int,
        heartbeat_interval: int,
    ) -> None:

        while True:
            await asyncio.sleep(heartbeat_interval)

            lease_expires_at = (
                await self.workflow_stage_execution_repository.renew_lease(
                    workflow_run_id=workflow_run_id,
                    stage_execution_id=stage_execution_id,
                    lease_token=lease_token,
                    generation=generation,
                    lease_seconds=lease_seconds,
                )
            )

            logger.debug(
                "Workflow lease renewed: workflow_run_id=%s "
                "stage_execution_id=%s lease_expires_at=%s",
                workflow_run_id,
                stage_execution_id,
                lease_expires_at,
            )

    @staticmethod
    async def _stop_heartbeat(
        heartbeat_task: asyncio.Task[None],
    ) -> None:
        heartbeat_task.cancel()

        results = await asyncio.gather(
            heartbeat_task,
            return_exceptions=True,
        )

        heartbeat_result = results[0]

        if isinstance(heartbeat_result, BaseException) and not isinstance(
            heartbeat_result,
            asyncio.CancelledError,
        ):
            raise heartbeat_result

    @staticmethod
    async def _cancel_tasks(
        *tasks: asyncio.Task[Any],
    ) -> None:
        for task in tasks:
            if not task.done():
                task.cancel()

        await asyncio.gather(
            *tasks,
            return_exceptions=True,
        )
