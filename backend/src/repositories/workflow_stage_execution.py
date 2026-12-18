import time
from uuid import uuid4

from sqlalchemy import select

from src.models.workflow_stage_execution import WorkflowStageExecutionModel
from src.pkg.db import IHandler

from src.models.workflow_run import WorkflowRunModel
from src.models.outbox_event import OutboxEventModel


class LeaseOwnershipError(Exception):
    """Raised when a worker no longer owns the execution lease."""


class WorkflowStageExecutionRepository:

    def __init__(self, db_handler: IHandler) -> None:
        self.db_handler = db_handler

    async def create(
        self,
        workflow_run_id: str,
        stage: str,
    ) -> WorkflowStageExecutionModel:
        now = int(time.time())

        stage_execution = WorkflowStageExecutionModel(
            id=str(uuid4()),
            workflow_run_id=workflow_run_id,
            stage=stage,
            status="pending",
            attempt=0,
            created_at=now,
            updated_at=now,
        )

        async with await self.db_handler.get_async_session() as session:
            async with session.begin():
                session.add(stage_execution)
                await session.flush()
                await session.refresh(stage_execution)
                session.expunge(stage_execution)

        return stage_execution

    async def get_by_id(
        self,
        stage_execution_id: str,
    ) -> WorkflowStageExecutionModel | None:
        async with await self.db_handler.get_async_session() as session:
            result = await session.execute(
                select(WorkflowStageExecutionModel).where(
                    WorkflowStageExecutionModel.id == stage_execution_id,
                    WorkflowStageExecutionModel.deleted_at.is_(None),
                )
            )

            stage_execution = result.scalar_one_or_none()

            if stage_execution is not None:
                session.expunge(stage_execution)

            return stage_execution

    async def get_by_workflow_run_and_stage(
        self,
        workflow_run_id: str,
        stage: str,
    ) -> WorkflowStageExecutionModel | None:
        async with await self.db_handler.get_async_session() as session:
            result = await session.execute(
                select(WorkflowStageExecutionModel).where(
                    WorkflowStageExecutionModel.workflow_run_id == workflow_run_id,
                    WorkflowStageExecutionModel.stage == stage,
                    WorkflowStageExecutionModel.deleted_at.is_(None),
                )
            )

            stage_execution = result.scalar_one_or_none()

            if stage_execution is not None:
                session.expunge(stage_execution)

            return stage_execution

    async def list_by_workflow_run(
        self,
        workflow_run_id: str,
    ) -> list[WorkflowStageExecutionModel]:
        async with await self.db_handler.get_async_session() as session:
            result = await session.execute(
                select(WorkflowStageExecutionModel)
                .where(
                    WorkflowStageExecutionModel.workflow_run_id == workflow_run_id,
                    WorkflowStageExecutionModel.deleted_at.is_(None),
                )
                .order_by(WorkflowStageExecutionModel.created_at.asc())
            )

            stage_executions = list(result.scalars().all())

            for stage_execution in stage_executions:
                session.expunge(stage_execution)

            return stage_executions

    async def update_status(
        self,
        stage_execution_id: str,
        status: str,
        attempt: int | None = None,
        task_id: str | None = None,
        error: str | None = None,
    ) -> WorkflowStageExecutionModel | None:
        now = int(time.time())

        async with await self.db_handler.get_async_session() as session:
            async with session.begin():
                result = await session.execute(
                    select(WorkflowStageExecutionModel).where(
                        WorkflowStageExecutionModel.id == stage_execution_id,
                        WorkflowStageExecutionModel.deleted_at.is_(None),
                    )
                )

                stage_execution = result.scalar_one_or_none()

                if stage_execution is None:
                    return None

                stage_execution.status = status
                stage_execution.updated_at = now

                if attempt is not None:
                    stage_execution.attempt = attempt

                if task_id is not None:
                    stage_execution.task_id = task_id

                if error is not None:
                    stage_execution.error = error

                if status == "running" and stage_execution.started_at is None:
                    stage_execution.started_at = now

                if status in ("completed", "failed"):
                    stage_execution.completed_at = now

                await session.flush()
                await session.refresh(stage_execution)
                session.expunge(stage_execution)

        return stage_execution

    async def acquire_lease(
        self,
        workflow_run_id: str,
        stage_execution_id: str,
        task_id: str,
        expected_generation: int,
        lease_seconds: int = 60,
    ) -> dict[str, int | str]:
        if expected_generation < 0:
            raise ValueError("expected_generation must be non-negative")

        if lease_seconds <= 0:
            raise ValueError("lease_seconds must be greater than zero")

        now = int(time.time())
        lease_token = str(uuid4())
        lease_expires_at = now + lease_seconds

        async with await self.db_handler.get_async_session() as session:
            async with session.begin():
                # Always lock stage first.
                stage_result = await session.execute(
                    select(WorkflowStageExecutionModel)
                    .where(
                        WorkflowStageExecutionModel.id == stage_execution_id,
                        WorkflowStageExecutionModel.workflow_run_id == workflow_run_id,
                        WorkflowStageExecutionModel.deleted_at.is_(None),
                    )
                    .with_for_update()
                )
                stage = stage_result.scalar_one_or_none()

                if stage is None:
                    raise ValueError(f"Stage execution not found: {stage_execution_id}")

                # Then lock workflow run.
                run_result = await session.execute(
                    select(WorkflowRunModel)
                    .where(
                        WorkflowRunModel.id == workflow_run_id,
                        WorkflowRunModel.deleted_at.is_(None),
                    )
                    .with_for_update()
                )
                workflow_run = run_result.scalar_one_or_none()

                if workflow_run is None:
                    raise ValueError(f"Workflow run not found: {workflow_run_id}")

                if stage.status not in ("pending", "queued"):
                    raise LeaseOwnershipError(
                        f"Stage cannot be acquired from status: {stage.status}"
                    )

                # Reject stale or duplicate dispatch events.
                if stage.generation != expected_generation:
                    raise LeaseOwnershipError(
                        "Stage generation changed before lease acquisition: "
                        f"expected={expected_generation}, "
                        f"actual={stage.generation}"
                    )

                if workflow_run.status not in ("queued", "running"):
                    raise LeaseOwnershipError(
                        f"Workflow cannot be acquired from status: "
                        f"{workflow_run.status}"
                    )

                # Acquire a new generation.
                stage.generation += 1
                stage.attempt += 1
                stage.lease_token = lease_token
                stage.lease_expires_at = lease_expires_at
                stage.heartbeat_at = now
                stage.status = "running"
                stage.task_id = task_id
                stage.error = None
                stage.updated_at = now

                if stage.started_at is None:
                    stage.started_at = now

                workflow_run.status = "running"
                workflow_run.heartbeat_at = now
                workflow_run.lease_expires_at = lease_expires_at
                workflow_run.current_stage = stage.stage
                workflow_run.error = None
                workflow_run.updated_at = now

                if workflow_run.started_at is None:
                    workflow_run.started_at = now

                await session.flush()

                result = {
                    "lease_token": lease_token,
                    "generation": stage.generation,
                    "attempt": stage.attempt,
                    "lease_expires_at": lease_expires_at,
                }

        return result

    async def renew_lease(
        self,
        workflow_run_id: str,
        stage_execution_id: str,
        lease_token: str,
        generation: int,
        lease_seconds: int = 60,
    ) -> int:
        now = int(time.time())
        lease_expires_at = now + lease_seconds

        async with await self.db_handler.get_async_session() as session:
            async with session.begin():
                stage_result = await session.execute(
                    select(WorkflowStageExecutionModel)
                    .where(
                        WorkflowStageExecutionModel.id == stage_execution_id,
                        WorkflowStageExecutionModel.workflow_run_id == workflow_run_id,
                        WorkflowStageExecutionModel.deleted_at.is_(None),
                    )
                    .with_for_update()
                )
                stage = stage_result.scalar_one_or_none()

                if stage is None:
                    raise LeaseOwnershipError("Stage execution not found")

                run_result = await session.execute(
                    select(WorkflowRunModel)
                    .where(
                        WorkflowRunModel.id == workflow_run_id,
                        WorkflowRunModel.deleted_at.is_(None),
                    )
                    .with_for_update()
                )
                workflow_run = run_result.scalar_one_or_none()

                if workflow_run is None:
                    raise LeaseOwnershipError("Workflow run not found")

                if (
                    stage.status != "running"
                    or stage.lease_token != lease_token
                    or stage.generation != generation
                    or stage.lease_expires_at is None
                    or stage.lease_expires_at <= now
                ):  # type: ignore
                    raise LeaseOwnershipError(
                        "Worker no longer owns the stage execution lease"
                    )

                stage.heartbeat_at = now
                stage.lease_expires_at = lease_expires_at
                stage.updated_at = now

                workflow_run.heartbeat_at = now
                workflow_run.lease_expires_at = lease_expires_at
                workflow_run.updated_at = now

                await session.flush()

        return lease_expires_at

    async def complete_stage(
        self,
        workflow_run_id: str,
        stage_execution_id: str,
        lease_token: str,
        generation: int,
    ) -> None:
        now = int(time.time())

        async with await self.db_handler.get_async_session() as session:
            async with session.begin():
                stage_result = await session.execute(
                    select(WorkflowStageExecutionModel)
                    .where(
                        WorkflowStageExecutionModel.id == stage_execution_id,
                        WorkflowStageExecutionModel.workflow_run_id == workflow_run_id,
                        WorkflowStageExecutionModel.deleted_at.is_(None),
                    )
                    .with_for_update()
                )
                stage = stage_result.scalar_one_or_none()

                if stage is None:
                    raise LeaseOwnershipError("Stage execution not found")

                if (
                    stage.status != "running"
                    or stage.lease_token != lease_token
                    or stage.generation != generation
                    or stage.lease_expires_at is None
                    or stage.lease_expires_at <= now
                ):  # type: ignore
                    raise LeaseOwnershipError(
                        "Worker cannot complete a stage it no longer owns"
                    )

                run_result = await session.execute(
                    select(WorkflowRunModel)
                    .where(
                        WorkflowRunModel.id == workflow_run_id,
                        WorkflowRunModel.deleted_at.is_(None),
                    )
                    .with_for_update()
                )
                workflow_run = run_result.scalar_one_or_none()

                if workflow_run is None:
                    raise LeaseOwnershipError("Workflow run not found")

                stage.status = "completed"
                stage.completed_at = now
                stage.heartbeat_at = now
                stage.lease_token = None
                stage.lease_expires_at = None
                stage.updated_at = now

                workflow_run.heartbeat_at = now
                workflow_run.lease_expires_at = None
                workflow_run.updated_at = now

                await session.flush()

    async def verify_lease(
        self,
        workflow_run_id: str,
        stage_execution_id: str,
        lease_token: str,
        generation: int,
    ) -> None:
        now = int(time.time())

        async with await self.db_handler.get_async_session() as session:
            async with session.begin():
                # Lock stage first, following the same lock order
                # used by acquire_lease(), renew_lease() and complete_stage().
                stage_result = await session.execute(
                    select(WorkflowStageExecutionModel)
                    .where(
                        WorkflowStageExecutionModel.id == stage_execution_id,
                        WorkflowStageExecutionModel.workflow_run_id == workflow_run_id,
                        WorkflowStageExecutionModel.deleted_at.is_(None),
                    )
                    .with_for_update()
                )
                stage = stage_result.scalar_one_or_none()

                if stage is None:
                    raise LeaseOwnershipError("Stage execution not found")

                run_result = await session.execute(
                    select(WorkflowRunModel)
                    .where(
                        WorkflowRunModel.id == workflow_run_id,
                        WorkflowRunModel.deleted_at.is_(None),
                    )
                    .with_for_update()
                )
                workflow_run = run_result.scalar_one_or_none()

                if workflow_run is None:
                    raise LeaseOwnershipError("Workflow run not found")

                # Verify stage lease ownership.
                if (
                    stage.status != "running"
                    or stage.lease_token != lease_token
                    or stage.generation != generation
                    or stage.lease_expires_at is None
                    or stage.lease_expires_at <= now
                ):  # type: ignore
                    raise LeaseOwnershipError(
                        "Worker no longer owns the stage execution lease"
                    )

                # Verify workflow run is still owned by this stage.
                if (
                    workflow_run.status != "running"
                    or workflow_run.current_stage != stage.stage
                    or workflow_run.lease_expires_at is None
                    or workflow_run.lease_expires_at <= now
                ):  # type: ignore
                    raise LeaseOwnershipError("Workflow run lease is no longer valid")

    async def release_lease(
        self,
        workflow_run_id: str,
        stage_execution_id: str,
        lease_token: str,
        generation: int,
        error: str,
    ) -> None:
        now = int(time.time())

        async with await self.db_handler.get_async_session() as session:
            async with session.begin():
                stage_result = await session.execute(
                    select(WorkflowStageExecutionModel)
                    .where(
                        WorkflowStageExecutionModel.id == stage_execution_id,
                        WorkflowStageExecutionModel.workflow_run_id == workflow_run_id,
                        WorkflowStageExecutionModel.deleted_at.is_(None),
                    )
                    .with_for_update()
                )
                stage = stage_result.scalar_one_or_none()

                if stage is None:
                    raise LeaseOwnershipError("Stage execution not found")

                run_result = await session.execute(
                    select(WorkflowRunModel)
                    .where(
                        WorkflowRunModel.id == workflow_run_id,
                        WorkflowRunModel.deleted_at.is_(None),
                    )
                    .with_for_update()
                )
                workflow_run = run_result.scalar_one_or_none()

                if workflow_run is None:
                    raise LeaseOwnershipError("Workflow run not found")

                if (
                    stage.status != "running"
                    or stage.lease_token != lease_token
                    or stage.generation != generation
                ):  # type: ignore
                    raise LeaseOwnershipError(
                        "Worker cannot release a lease it no longer owns"
                    )

                if (
                    workflow_run.status != "running"
                    or workflow_run.current_stage != stage.stage
                ):  # type: ignore
                    raise LeaseOwnershipError(
                        "Workflow run is no longer owned by this stage"
                    )

                # Return the stage to the queue for another attempt.
                stage.status = "queued"
                stage.error = error[:1000]
                stage.lease_token = None
                stage.lease_expires_at = None
                stage.heartbeat_at = now
                stage.updated_at = now

                # Release the workflow-level lease as well.
                workflow_run.status = "queued"
                workflow_run.error = error[:1000]
                workflow_run.lease_expires_at = None
                workflow_run.heartbeat_at = now
                workflow_run.updated_at = now

                await session.flush()

    async def fail_queued_stage(
        self,
        workflow_run_id: str,
        stage_execution_id: str,
        task_id: str,
        expected_attempt: int,
        expected_generation: int,
        error: str,
    ) -> None:
        now = int(time.time())
        safe_error = error[:1000]

        async with await self.db_handler.get_async_session() as session:
            async with session.begin():
                stage_result = await session.execute(
                    select(WorkflowStageExecutionModel)
                    .where(
                        WorkflowStageExecutionModel.id == stage_execution_id,
                        WorkflowStageExecutionModel.workflow_run_id == workflow_run_id,
                        WorkflowStageExecutionModel.deleted_at.is_(None),
                    )
                    .with_for_update()
                )
                stage = stage_result.scalar_one_or_none()

                if stage is None:
                    raise LeaseOwnershipError("Stage execution not found")

                run_result = await session.execute(
                    select(WorkflowRunModel)
                    .where(
                        WorkflowRunModel.id == workflow_run_id,
                        WorkflowRunModel.deleted_at.is_(None),
                    )
                    .with_for_update()
                )
                workflow_run = run_result.scalar_one_or_none()

                if workflow_run is None:
                    raise LeaseOwnershipError("Workflow run not found")

                if (
                    stage.status != "queued"
                    or stage.task_id != task_id
                    or stage.attempt != expected_attempt
                    or stage.generation != expected_generation
                ):  # type: ignore
                    raise LeaseOwnershipError(
                        "Stage execution ownership changed before terminal failure"
                    )

                if (
                    workflow_run.status != "queued"
                    or workflow_run.current_stage != stage.stage
                ):  # type: ignore
                    raise LeaseOwnershipError(
                        "Workflow run is no longer owned by this stage"
                    )

                stage.status = "failed"
                stage.error = safe_error
                stage.completed_at = now
                stage.heartbeat_at = now
                stage.lease_token = None
                stage.lease_expires_at = None
                stage.updated_at = now

                workflow_run.status = "failed"
                workflow_run.error = safe_error
                workflow_run.completed_at = now
                workflow_run.heartbeat_at = now
                workflow_run.lease_expires_at = None
                workflow_run.updated_at = now

                await session.flush()

    async def fail_running_stage(
        self,
        workflow_run_id: str,
        stage_execution_id: str,
        task_id: str,
        lease_token: str,
        expected_attempt: int,
        expected_generation: int,
        error: str,
    ) -> None:
        now = int(time.time())
        safe_error = error[:1000]

        async with await self.db_handler.get_async_session() as session:
            async with session.begin():
                stage_result = await session.execute(
                    select(WorkflowStageExecutionModel)
                    .where(
                        WorkflowStageExecutionModel.id == stage_execution_id,
                        WorkflowStageExecutionModel.workflow_run_id == workflow_run_id,
                        WorkflowStageExecutionModel.deleted_at.is_(None),
                    )
                    .with_for_update()
                )
                stage = stage_result.scalar_one_or_none()

                if stage is None:
                    raise LeaseOwnershipError("Stage execution not found")

                run_result = await session.execute(
                    select(WorkflowRunModel)
                    .where(
                        WorkflowRunModel.id == workflow_run_id,
                        WorkflowRunModel.deleted_at.is_(None),
                    )
                    .with_for_update()
                )
                workflow_run = run_result.scalar_one_or_none()

                if workflow_run is None:
                    raise LeaseOwnershipError("Workflow run not found")

                if (
                    stage.status != "running"
                    or stage.task_id != task_id
                    or stage.lease_token != lease_token
                    or stage.attempt != expected_attempt
                    or stage.generation != expected_generation
                ):  # type: ignore
                    raise LeaseOwnershipError(
                        "Stage execution ownership changed before terminal failure"
                    )

                if (
                    workflow_run.status != "running"
                    or workflow_run.current_stage != stage.stage
                ):  # type: ignore
                    raise LeaseOwnershipError(
                        "Workflow run is no longer owned by this stage"
                    )

                stage.status = "failed"
                stage.error = safe_error
                stage.completed_at = now
                stage.heartbeat_at = now
                stage.lease_token = None
                stage.lease_expires_at = None
                stage.updated_at = now

                workflow_run.status = "failed"
                workflow_run.error = safe_error
                workflow_run.completed_at = now
                workflow_run.heartbeat_at = now
                workflow_run.lease_expires_at = None
                workflow_run.updated_at = now

                await session.flush()

    async def release_lease_and_schedule_retry(
        self,
        workflow_run_id: str,
        stage_execution_id: str,
        lease_token: str,
        generation: int,
        initial_state: dict[str, Any],
        error: str,
    ) -> str:
        now = int(time.time())
        outbox_event_id = str(uuid4())
        safe_error = error[:1000]

        async with await self.db_handler.get_async_session() as session:
            async with session.begin():
                # Always lock stage first.
                stage_result = await session.execute(
                    select(WorkflowStageExecutionModel)
                    .where(
                        WorkflowStageExecutionModel.id == stage_execution_id,
                        WorkflowStageExecutionModel.workflow_run_id == workflow_run_id,
                        WorkflowStageExecutionModel.deleted_at.is_(None),
                    )
                    .with_for_update()
                )
                stage = stage_result.scalar_one_or_none()

                if stage is None:
                    raise LeaseOwnershipError("Stage execution not found")

                # Then lock workflow run.
                run_result = await session.execute(
                    select(WorkflowRunModel)
                    .where(
                        WorkflowRunModel.id == workflow_run_id,
                        WorkflowRunModel.deleted_at.is_(None),
                    )
                    .with_for_update()
                )
                workflow_run = run_result.scalar_one_or_none()

                if workflow_run is None:
                    raise LeaseOwnershipError("Workflow run not found")

                if (
                    stage.status != "running"
                    or stage.lease_token != lease_token
                    or stage.generation != generation
                ):  # type: ignore
                    raise LeaseOwnershipError(
                        "Worker cannot release a lease it no longer owns"
                    )

                if (
                    workflow_run.status != "running"
                    or workflow_run.current_stage != stage.stage
                ):  # type: ignore
                    raise LeaseOwnershipError(
                        "Workflow run is no longer owned by this stage"
                    )

                # Release the stage lease.
                stage.status = "queued"
                stage.error = safe_error
                stage.lease_token = None
                stage.lease_expires_at = None
                stage.heartbeat_at = now
                stage.updated_at = now

                # Release the workflow-level lease.
                workflow_run.status = "queued"
                workflow_run.error = safe_error
                workflow_run.lease_expires_at = None
                workflow_run.heartbeat_at = now
                workflow_run.updated_at = now

                # Schedule the retry through the transactional outbox.
                outbox_event = OutboxEventModel(
                    id=outbox_event_id,
                    event_type="requirement_analysis",
                    aggregate_id=workflow_run_id,
                    payload={
                        "workflow_run_id": workflow_run_id,
                        "stage_execution_id": stage_execution_id,
                        "initial_state": initial_state,
                        "generation": generation,
                    },
                    status="pending",
                    attempts=0,
                    available_at=now,
                    created_at=now,
                    updated_at=now,
                    claim_token=None,
                    deduplication_key=(
                        f"workflow-stage:{stage_execution_id}:generation:{generation}"
                    ),
                )

                session.add(outbox_event)
                await session.flush()

        return outbox_event_id

    async def recover_expired_lease(
        self,
        workflow_run_id: str,
        stage_execution_id: str,
    ) -> str | None:
        """Requeue an expired stage and atomically schedule its recovery."""
        now = int(time.time())

        async with await self.db_handler.get_async_session() as session:
            async with session.begin():
                # Lock stage first.
                stage_result = await session.execute(
                    select(WorkflowStageExecutionModel)
                    .where(
                        WorkflowStageExecutionModel.id == stage_execution_id,
                        WorkflowStageExecutionModel.workflow_run_id == workflow_run_id,
                        WorkflowStageExecutionModel.deleted_at.is_(None),
                    )
                    .with_for_update()
                )
                stage = stage_result.scalar_one_or_none()

                if stage is None:
                    return None

                # Revalidate after acquiring the lock.
                if (
                    stage.status != "running"
                    or stage.lease_expires_at is None
                    or stage.lease_expires_at > now
                ):  # type: ignore
                    return None

                # Lock workflow run second.
                run_result = await session.execute(
                    select(WorkflowRunModel)
                    .where(
                        WorkflowRunModel.id == workflow_run_id,
                        WorkflowRunModel.deleted_at.is_(None),
                    )
                    .with_for_update()
                )
                workflow_run = run_result.scalar_one_or_none()

                if workflow_run is None:
                    raise LeaseOwnershipError("Workflow run not found")

                if (
                    workflow_run.status != "running"
                    or workflow_run.current_stage != stage.stage
                ):  # type: ignore
                    raise LeaseOwnershipError(
                        "Workflow run is no longer owned by this stage"
                    )

                # Recover the original input from the first dispatch event.
                source_result = await session.execute(
                    select(OutboxEventModel)
                    .where(
                        OutboxEventModel.aggregate_id == workflow_run_id,
                        OutboxEventModel.event_type == "requirement_analysis",
                    )
                    .order_by(OutboxEventModel.created_at.asc())
                    .limit(1)
                )
                source_event = source_result.scalar_one_or_none()

                if source_event is None:
                    raise ValueError("Original workflow dispatch event not found")

                initial_state = source_event.payload.get("initial_state")

                if not isinstance(initial_state, dict):
                    raise ValueError(
                        "Original workflow dispatch has invalid initial_state"
                    )

                # Fence the expired worker.
                stage.generation += 1
                new_generation = stage.generation

                stage.status = "queued"
                stage.task_id = None
                stage.error = "Worker lease expired; scheduling recovery"
                stage.lease_token = None
                stage.lease_expires_at = None
                stage.heartbeat_at = now
                stage.updated_at = now

                workflow_run.status = "queued"
                workflow_run.error = stage.error
                workflow_run.lease_expires_at = None
                workflow_run.heartbeat_at = now
                workflow_run.updated_at = now

                # Schedule recovery in the same transaction.
                outbox_event_id = str(uuid4())

                session.add(
                    OutboxEventModel(
                        id=outbox_event_id,
                        event_type=source_event.event_type,
                        aggregate_id=workflow_run_id,
                        payload={
                            "workflow_run_id": workflow_run_id,
                            "stage_execution_id": stage_execution_id,
                            "initial_state": initial_state,
                            "generation": new_generation,
                        },
                        status="pending",
                        attempts=0,
                        available_at=now,
                        created_at=now,
                        updated_at=now,
                        claim_token=None,
                        deduplication_key=(
                            f"workflow-stage:{stage_execution_id}:"
                            f"generation:{new_generation}"
                        ),
                    )
                )

                await session.flush()

        return outbox_event_id
