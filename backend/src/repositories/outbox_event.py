import time
from uuid import uuid4
from typing import Any

from src.models.outbox_event import OutboxEventModel
from src.models.workflow_run import WorkflowRunModel
from src.models.workflow_stage_execution import WorkflowStageExecutionModel
from src.pkg.db import IHandler
from sqlalchemy import or_, select


class OutboxClaimOwnershipError(Exception):
    pass


class OutboxEventRepository:
    def __init__(self, db_handler: IHandler) -> None:
        self.db_handler = db_handler

    async def create_workflow_dispatch(
        self,
        process_id: str,
        stage: str,
        initial_state: dict[str, Any],
    ) -> tuple[str, str, str]:
        """
        Atomically create a workflow run, its initial stage execution,
        and an outbox event.

        Returns:
            Tuple of workflow_run_id, stage_execution_id, outbox_event_id.
        """
        now = int(time.time())

        workflow_run_id = str(uuid4())
        stage_execution_id = str(uuid4())
        outbox_event_id = str(uuid4())

        workflow_run = WorkflowRunModel(
            id=workflow_run_id,
            process_id=process_id,
            status="queued",
            current_stage=stage,
            created_at=now,
            updated_at=now,
        )

        stage_execution = WorkflowStageExecutionModel(
            id=stage_execution_id,
            workflow_run_id=workflow_run_id,
            stage=stage,
            status="queued",
            attempt=0,
            created_at=now,
            updated_at=now,
        )

        outbox_event = OutboxEventModel(
            id=outbox_event_id,
            event_type="requirement_analysis",
            aggregate_id=workflow_run_id,
            payload={
                "workflow_run_id": workflow_run_id,
                "stage_execution_id": stage_execution_id,
                "initial_state": initial_state,
                "generation": 0,
            },
            status="pending",
            attempts=0,
            available_at=now,
            created_at=now,
            updated_at=now,
            claim_token=None,
            deduplication_key=(f"workflow-stage:{stage_execution_id}:generation:0"),
        )

        async with await self.db_handler.get_async_session() as session:
            async with session.begin():
                session.add_all(
                    [
                        workflow_run,
                        stage_execution,
                        outbox_event,
                    ]
                )
                await session.flush()

        return (
            workflow_run_id,
            stage_execution_id,
            outbox_event_id,
        )

    async def claim_pending_events(
        self,
        batch_size: int = 10,
        lease_seconds: int = 60,
    ) -> list[dict[str, Any]]:
        now = int(time.time())
        locked_until = now + lease_seconds

        claimed_events: list[dict[str, Any]] = []

        async with await self.db_handler.get_async_session() as session:
            async with session.begin():
                statement = (
                    select(OutboxEventModel)
                    .where(
                        OutboxEventModel.available_at <= now,
                        or_(
                            OutboxEventModel.status == "pending",
                            (
                                (OutboxEventModel.status == "processing")
                                & (OutboxEventModel.locked_until <= now)
                            ),
                        ),
                    )
                    .order_by(OutboxEventModel.created_at.asc())
                    .limit(batch_size)
                    .with_for_update(skip_locked=True)
                )

                result = await session.execute(statement)
                events = result.scalars().all()

                for event in events:
                    claim_token = str(uuid4())

                    event.status = "processing"
                    event.attempts += 1
                    event.locked_until = locked_until
                    event.claim_token = claim_token
                    event.updated_at = now

                    claimed_events.append(
                        {
                            "id": event.id,
                            "event_type": event.event_type,
                            "payload": event.payload,
                            "attempts": event.attempts,
                            "claim_token": claim_token,
                        }
                    )

                await session.flush()

        return claimed_events

    async def mark_published(
        self,
        event_id: str,
        claim_token: str,
    ) -> None:
        now = int(time.time())

        async with await self.db_handler.get_async_session() as session:
            async with session.begin():
                event = await self._get_claimed_event(
                    session,
                    event_id,
                    claim_token,
                )

                event.status = "published"
                event.published_at = now
                event.locked_until = None
                event.claim_token = None
                event.error = None
                event.updated_at = now

                await session.flush()

    async def schedule_retry(
        self,
        event_id: str,
        claim_token: str,
        error: str,
        max_attempts: int = 5,
    ) -> None:
        now = int(time.time())

        async with await self.db_handler.get_async_session() as session:
            async with session.begin():
                event = await self._get_claimed_event(
                    session,
                    event_id,
                    claim_token,
                )

                event.locked_until = None
                event.claim_token = None
                event.error = error[:1000]
                event.updated_at = now

                if event.attempts >= max_attempts:
                    event.status = "failed"
                else:
                    delay = min(2**event.attempts, 300)
                    event.status = "pending"
                    event.available_at = now + delay

                await session.flush()

    @staticmethod
    async def _get_claimed_event(
        session: Any,
        event_id: str,
        claim_token: str,
    ) -> OutboxEventModel:
        statement = (
            select(OutboxEventModel)
            .where(OutboxEventModel.id == event_id)
            .with_for_update()
        )

        result = await session.execute(statement)
        event = result.scalar_one_or_none()

        if event is None:
            raise ValueError(f"Outbox event not found: {event_id}")

        if event.status != "processing" or event.claim_token != claim_token:
            raise OutboxClaimOwnershipError(f"Outbox claim ownership lost: {event_id}")

        return event
