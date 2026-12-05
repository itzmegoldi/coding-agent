from __future__ import annotations

import time
from typing import Optional
from uuid import uuid4

from sqlalchemy import select

from src.models.process_input import ProcessInputModel
from src.pkg.db import IHandler


class ProcessInputRepository:

    def __init__(self, db_handler: IHandler):
        self.db_handler = db_handler

    async def create(
        self,
        process_id: str,
        input_type: str,
        content: Optional[str] = None,
        filename: Optional[str] = None,
        content_type: Optional[str] = None,
        file_size: Optional[int] = None,
        storage_key: Optional[str] = None,
        checksum: Optional[str] = None,
        status: str = "pending",
    ) -> ProcessInputModel:

        timestamp = int(time.time())

        process_input = ProcessInputModel(
            id=str(uuid4()),
            process_id=process_id,
            input_type=input_type,
            content=content,
            filename=filename,
            content_type=content_type,
            file_size=file_size,
            storage_key=storage_key,
            checksum=checksum,
            status=status,
            created_at=timestamp,
            updated_at=timestamp,
        )

        async with await self.db_handler.get_async_session() as session:
            async with session.begin():
                session.add(process_input)
                await session.flush()
                await session.refresh(process_input)
                session.expunge(process_input)

        return process_input

    async def get_by_id(
        self,
        process_id: str,
        input_id: str,
    ) -> Optional[ProcessInputModel]:

        async with await self.db_handler.get_async_session() as session:
            result = await session.execute(
                select(ProcessInputModel).where(
                    ProcessInputModel.id == input_id,
                    ProcessInputModel.process_id == process_id,
                    ProcessInputModel.deleted_at.is_(None),  # type: ignore
                )
            )

            return result.scalar_one_or_none()

    async def list_by_process(
        self,
        process_id: str,
    ) -> list[ProcessInputModel]:

        async with await self.db_handler.get_async_session() as session:
            result = await session.execute(
                select(ProcessInputModel)
                .where(
                    ProcessInputModel.process_id == process_id,
                    ProcessInputModel.deleted_at.is_(None),  # type: ignore
                )
                .order_by(ProcessInputModel.created_at.desc())
            )

            return list(result.scalars().all())

    async def update_status(
        self,
        process_id: str,
        input_id: str,
        status: str,
    ) -> Optional[ProcessInputModel]:
        async with await self.db_handler.get_async_session() as session:
            async with session.begin():
                result = await session.execute(
                    select(ProcessInputModel).where(
                        ProcessInputModel.id == input_id,
                        ProcessInputModel.process_id == process_id,
                        ProcessInputModel.deleted_at.is_(None),  # type: ignore
                    )
                )

                process_input = result.scalar_one_or_none()

                if process_input is None:
                    return None

                process_input.status = status  # type: ignore
                process_input.updated_at = int(time.time())  # type: ignore

                await session.flush()
                await session.refresh(process_input)
                session.expunge(process_input)

            return process_input

    async def soft_delete(
        self,
        process_id: str,
        input_id: str,
    ) -> bool:

        async with await self.db_handler.get_async_session() as session:
            async with session.begin():
                result = await session.execute(
                    select(ProcessInputModel).where(
                        ProcessInputModel.id == input_id,
                        ProcessInputModel.process_id == process_id,
                        ProcessInputModel.deleted_at.is_(None),  # type: ignore
                    )
                )

                process_input = result.scalar_one_or_none()

                if process_input is None:
                    return False

                timestamp = int(time.time())
                process_input.deleted_at = timestamp  # type: ignore
                process_input.updated_at = timestamp  # type: ignore

            return True

    async def update_storage_key(
        self,
        process_id: str,
        input_id: str,
        storage_key: str,
    ) -> Optional[ProcessInputModel]:

        async with await self.db_handler.get_async_session() as session:
            async with session.begin():
                result = await session.execute(
                    select(ProcessInputModel).where(
                        ProcessInputModel.id == input_id,
                        ProcessInputModel.process_id == process_id,
                        ProcessInputModel.deleted_at.is_(None),  # type: ignore
                    )
                )

                process_input = result.scalar_one_or_none()

                if process_input is None:
                    return None

                process_input.storage_key = storage_key  # type: ignore
                process_input.updated_at = int(time.time())  # type: ignore

                await session.flush()
                await session.refresh(process_input)
                session.expunge(process_input)

            return process_input
