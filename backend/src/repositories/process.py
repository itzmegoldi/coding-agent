
import time
from uuid import uuid4

from sqlalchemy import func, select

from src.models.process import ProcessModel
from src.pkg.db import IHandler


class ProcessRepository:

    def __init__(self, db_handler: IHandler) -> None:
        self.db_handler = db_handler

    async def create(
        self,
        name: str,
        description: str | None,
        process_type: str,
    ) -> ProcessModel:
        timestamp = int(time.time())

        process = ProcessModel(
            id=str(uuid4()),
            name=name,
            description=description,
            process_type=process_type,
            status="draft",
            created_at=timestamp,
            updated_at=timestamp,
        )

        async with await self.db_handler.get_async_session() as session:
            async with session.begin():
                session.add(process)
                await session.flush()

            # The existing session factory uses expire_on_commit=True.
            # Refresh before detaching so attributes remain accessible.
            await session.refresh(process)
            session.expunge(process)

        return process

    async def get_by_id(self, process_id: str) -> ProcessModel | None:
        async with await self.db_handler.get_async_session() as session:
            result = await session.execute(
                select(ProcessModel).where(
                    ProcessModel.id == process_id,
                    ProcessModel.deleted_at.is_(None),
                )
            )
            return result.scalar_one_or_none()

    async def list_all(
        self,
        limit: int = 20,
        offset: int = 0,
    ) -> tuple[list[ProcessModel], int]:
        async with await self.db_handler.get_async_session() as session:
            query = (
                select(ProcessModel)
                .where(ProcessModel.deleted_at.is_(None))
                .order_by(ProcessModel.created_at.desc())
                .limit(limit)
                .offset(offset)
            )

            count_query = (
                select(func.count())
                .select_from(ProcessModel)
                .where(ProcessModel.deleted_at.is_(None))
            )

            result = await session.execute(query)
            count_result = await session.execute(count_query)

            return (
                list(result.scalars().all()),
                count_result.scalar_one(),
            )
