import time
from uuid import uuid4

from sqlalchemy import select

from src.models.workflow_run import WorkflowRunModel
from src.pkg.db import IHandler


class WorkflowRunRepository:

    def __init__(self, db_handler: IHandler) -> None:
        self.db_handler = db_handler

    async def create(
        self,
        process_id: str,
    ) -> WorkflowRunModel:
        now = int(time.time())

        workflow_run = WorkflowRunModel(
            id=str(uuid4()),
            process_id=process_id,
            status="queued",
            created_at=now,
            updated_at=now,
        )

        async with await self.db_handler.get_async_session() as session:
            async with session.begin():
                session.add(workflow_run)
                await session.flush()
                await session.refresh(workflow_run)
                session.expunge(workflow_run)

        return workflow_run

    async def get_by_id(
        self,
        workflow_run_id: str,
    ) -> WorkflowRunModel | None:
        async with await self.db_handler.get_async_session() as session:
            result = await session.execute(
                select(WorkflowRunModel).where(
                    WorkflowRunModel.id == workflow_run_id,
                    WorkflowRunModel.deleted_at.is_(None),
                )
            )

            workflow_run = result.scalar_one_or_none()

            if workflow_run is not None:
                session.expunge(workflow_run)

            return workflow_run

    async def list_by_process(
        self,
        process_id: str,
        limit: int = 20,
        offset: int = 0,
    ) -> list[WorkflowRunModel]:
        async with await self.db_handler.get_async_session() as session:
            result = await session.execute(
                select(WorkflowRunModel)
                .where(
                    WorkflowRunModel.process_id == process_id,
                    WorkflowRunModel.deleted_at.is_(None),
                )
                .order_by(WorkflowRunModel.created_at.desc())
                .limit(limit)
                .offset(offset)
            )

            workflow_runs = list(result.scalars().all())

            for workflow_run in workflow_runs:
                session.expunge(workflow_run)

            return workflow_runs
