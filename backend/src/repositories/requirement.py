import hashlib
import json
from time import time
from typing import Optional
from uuid import uuid4

from sqlalchemy import func, select

from src.models.process import ProcessModel
from src.models.requirement import RequirementModel
from src.models.requirement_analysis_run import RequirementAnalysisRunModel
from src.models.requirement_gap import RequirementGapModel
from src.models.requirement_version import RequirementVersionModel
from src.pkg.db import IHandler


class AnalysisResultConflictError(Exception):
    """Raised when a workflow run is retried with a different result."""


class RequirementRepository:
    def __init__(self, db_handler: IHandler):
        self.db_handler = db_handler

    async def create(
        self,
        process_id: str,
        requirement_key: str,
        title: str,
        description: str,
        requirement_type: str,
        priority: str,
        acceptance_criteria: list[str],
        source_input_ids: list[str],
    ) -> RequirementModel:
        now = int(time())

        requirement = RequirementModel(
            id=str(uuid4()),
            process_id=process_id,
            requirement_key=requirement_key,
            title=title,
            description=description,
            requirement_type=requirement_type,
            priority=priority,
            status="draft",
            current_version=1,
            created_at=now,
            updated_at=now,
        )

        initial_version = RequirementVersionModel(
            id=str(uuid4()),
            requirement_id=requirement.id,
            version=1,
            title=title,
            description=description,
            acceptance_criteria=acceptance_criteria,
            source_input_ids=source_input_ids,
            change_summary="Initial requirement version",
            created_at=now,
            updated_at=now,
        )

        async with await self.db_handler.get_async_session() as session:
            async with session.begin():
                session.add(requirement)
                session.add(initial_version)
                await session.flush()
                await session.refresh(requirement)
                session.expunge(requirement)

        return requirement

    async def get_by_id(
        self,
        process_id: str,
        requirement_id: str,
    ) -> Optional[RequirementModel]:
        async with await self.db_handler.get_async_session() as session:
            result = await session.execute(
                select(RequirementModel).where(
                    RequirementModel.id == requirement_id,
                    RequirementModel.process_id == process_id,
                    RequirementModel.deleted_at.is_(None),
                )
            )
            requirement = result.scalar_one_or_none()

            if requirement is not None:
                session.expunge(requirement)

            return requirement

    async def get_by_key(
        self,
        process_id: str,
        requirement_key: str,
    ) -> Optional[RequirementModel]:
        async with await self.db_handler.get_async_session() as session:
            result = await session.execute(
                select(RequirementModel).where(
                    RequirementModel.process_id == process_id,
                    RequirementModel.requirement_key == requirement_key,
                    RequirementModel.deleted_at.is_(None),
                )
            )
            requirement = result.scalar_one_or_none()

            if requirement is not None:
                session.expunge(requirement)

            return requirement

    async def list_by_process(
        self,
        process_id: str,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[RequirementModel], int]:
        async with await self.db_handler.get_async_session() as session:
            filters = (
                RequirementModel.process_id == process_id,
                RequirementModel.deleted_at.is_(None),
            )

            count_result = await session.execute(
                select(func.count(RequirementModel.id)).where(*filters)
            )
            total = count_result.scalar_one()

            result = await session.execute(
                select(RequirementModel)
                .where(*filters)
                .order_by(RequirementModel.created_at.asc())
                .limit(limit)
                .offset(offset)
            )

            requirements = list(result.scalars().all())

            for requirement in requirements:
                session.expunge(requirement)

            return requirements, total

    async def get_versions(
        self,
        requirement_id: str,
    ) -> list[RequirementVersionModel]:
        async with await self.db_handler.get_async_session() as session:
            result = await session.execute(
                select(RequirementVersionModel)
                .where(
                    RequirementVersionModel.requirement_id == requirement_id,
                    RequirementVersionModel.deleted_at.is_(None),
                )
                .order_by(RequirementVersionModel.version.asc())
            )

            versions = list(result.scalars().all())

            for version in versions:
                session.expunge(version)

            return versions

    async def create_revision(
        self,
        requirement_id: str,
        title: str,
        description: str,
        acceptance_criteria: list[str],
        source_input_ids: list[str],
        change_summary: Optional[str] = None,
        created_by: Optional[str] = None,
    ) -> Optional[RequirementModel]:
        now = int(time())

        async with await self.db_handler.get_async_session() as session:
            async with session.begin():
                result = await session.execute(
                    select(RequirementModel)
                    .where(
                        RequirementModel.id == requirement_id,
                        RequirementModel.deleted_at.is_(None),
                    )
                    .with_for_update()
                )
                requirement = result.scalar_one_or_none()

                if requirement is None:
                    return None

                next_version = requirement.current_version + 1

                version = RequirementVersionModel(
                    id=str(uuid4()),
                    requirement_id=requirement.id,
                    version=next_version,
                    title=title,
                    description=description,
                    acceptance_criteria=acceptance_criteria,
                    source_input_ids=source_input_ids,
                    change_summary=change_summary,
                    created_by=created_by,
                    created_at=now,
                    updated_at=now,
                )

                requirement.title = title  # type: ignore
                requirement.description = description  # type: ignore
                requirement.current_version = next_version  # type: ignore
                requirement.updated_at = now  # type: ignore

                session.add(version)
                await session.flush()
                await session.refresh(requirement)
                session.expunge(requirement)

            return requirement

    async def update_status(
        self,
        requirement_id: str,
        status: str,
    ) -> Optional[RequirementModel]:
        async with await self.db_handler.get_async_session() as session:
            async with session.begin():
                result = await session.execute(
                    select(RequirementModel).where(
                        RequirementModel.id == requirement_id,
                        RequirementModel.deleted_at.is_(None),
                    )
                )
                requirement = result.scalar_one_or_none()

                if requirement is None:
                    return None

                requirement.status = status  # type: ignore
                requirement.updated_at = int(time())  # type: ignore

                await session.flush()
                await session.refresh(requirement)
                session.expunge(requirement)

            return requirement

    async def create_gap(
        self,
        process_id: str,
        gap_type: str,
        description: str,
        impact: str,
        question: str,
        suggested_answers: list[str],
        severity: str,
        requirement_id: Optional[str] = None,
    ) -> RequirementGapModel:
        now = int(time())

        gap = RequirementGapModel(
            id=str(uuid4()),
            process_id=process_id,
            requirement_id=requirement_id,
            gap_type=gap_type,
            description=description,
            impact=impact,
            question=question,
            suggested_answers=suggested_answers,
            severity=severity,
            status="open",
            created_at=now,
            updated_at=now,
        )

        async with await self.db_handler.get_async_session() as session:
            async with session.begin():
                session.add(gap)
                await session.flush()
                await session.refresh(gap)
                session.expunge(gap)

        return gap

    async def list_gaps(
        self,
        process_id: str,
        requirement_id: Optional[str] = None,
    ) -> list[RequirementGapModel]:
        async with await self.db_handler.get_async_session() as session:
            query = select(RequirementGapModel).where(
                RequirementGapModel.process_id == process_id,
                RequirementGapModel.deleted_at.is_(None),
            )

            if requirement_id is not None:
                query = query.where(
                    RequirementGapModel.requirement_id == requirement_id
                )

            result = await session.execute(
                query.order_by(RequirementGapModel.created_at.asc())
            )

            gaps = list(result.scalars().all())

            for gap in gaps:
                session.expunge(gap)

            return gaps

    async def resolve_gap(
        self,
        process_id: str,
        gap_id: str,
        resolution: str,
        status: str = "resolved",
    ) -> Optional[RequirementGapModel]:
        async with await self.db_handler.get_async_session() as session:
            async with session.begin():
                result = await session.execute(
                    select(RequirementGapModel).where(
                        RequirementGapModel.id == gap_id,
                        RequirementGapModel.process_id == process_id,
                        RequirementGapModel.deleted_at.is_(None),
                    )
                )
                gap = result.scalar_one_or_none()

                if gap is None:
                    return None

                gap.resolution = resolution  # type: ignore
                gap.status = status  # type: ignore
                gap.updated_at = int(time())  # type: ignore

                await session.flush()
                await session.refresh(gap)
                session.expunge(gap)

            return gap

    async def persist_analysis_result(
        self,
        process_id: str,
        workflow_run_id: str,
        requirements: list[dict],
        gaps: list[dict],
        source_input_ids: list[str],
    ) -> tuple[list[RequirementModel], list[RequirementGapModel]]:
        """Persist an analysis result atomically and idempotently."""

        if not workflow_run_id.strip():
            raise ValueError("Workflow run ID cannot be empty")

        def canonical_json(value: dict | list) -> str:
            return json.dumps(
                value,
                sort_keys=True,
                separators=(",", ":"),
                ensure_ascii=False,
            )

        normalized_requirements = sorted(
            requirements,
            key=canonical_json,
        )
        normalized_gaps = sorted(
            gaps,
            key=canonical_json,
        )
        normalized_source_input_ids = sorted(source_input_ids)

        result_payload = {
            "requirements": normalized_requirements,
            "gaps": normalized_gaps,
            "source_input_ids": normalized_source_input_ids,
        }

        result_hash = hashlib.sha256(
            canonical_json(result_payload).encode("utf-8")
        ).hexdigest()

        def stable_id(
            namespace: str,
            item: dict | str,
            occurrence: int = 1,
        ) -> str:
            value = canonical_json(item) if isinstance(item, dict) else item
            identity = (
                f"{process_id}:{workflow_run_id}:" f"{namespace}:{value}:{occurrence}"
            )
            return hashlib.sha256(identity.encode("utf-8")).hexdigest()

        def build_item_ids(
            namespace: str,
            items: list[dict],
        ) -> list[str]:
            occurrences: dict[str, int] = {}
            identifiers = []

            for item in items:
                item_key = canonical_json(item)
                occurrences[item_key] = occurrences.get(item_key, 0) + 1

                identifiers.append(
                    stable_id(
                        namespace,
                        item,
                        occurrences[item_key],
                    )
                )

            return identifiers

        requirement_ids = build_item_ids(
            "requirement",
            normalized_requirements,
        )
        gap_ids = build_item_ids("gap", normalized_gaps)

        persisted_requirements: list[RequirementModel] = []
        persisted_gaps: list[RequirementGapModel] = []

        now = int(time())

        async with await self.db_handler.get_async_session() as session:
            async with session.begin():
                # Serialize persistence for this process.
                process_result = await session.execute(
                    select(ProcessModel)
                    .where(
                        ProcessModel.id == process_id,
                        ProcessModel.deleted_at.is_(None),
                    )
                    .with_for_update()
                )
                process = process_result.scalar_one_or_none()

                if process is None:
                    raise ValueError("Process not found")

                # Check whether this execution was already persisted.
                run_result = await session.execute(
                    select(RequirementAnalysisRunModel).where(
                        RequirementAnalysisRunModel.process_id == process_id,
                        RequirementAnalysisRunModel.workflow_run_id == workflow_run_id,
                    )
                )
                analysis_run = run_result.scalar_one_or_none()

                if analysis_run is not None:
                    if analysis_run.result_hash != result_hash:  # type: ignore
                        raise AnalysisResultConflictError(
                            "Workflow run already exists with a different "
                            "analysis result"
                        )

                    # Same execution and same result: return existing data.
                    for identifier in requirement_ids:
                        result = await session.execute(
                            select(RequirementModel).where(
                                RequirementModel.id == identifier,
                                RequirementModel.process_id == process_id,
                                RequirementModel.deleted_at.is_(None),
                            )
                        )
                        requirement = result.scalar_one_or_none()

                        if requirement is None:
                            raise RuntimeError(
                                "Persisted analysis run is missing a "
                                "requirement record"
                            )

                        persisted_requirements.append(requirement)

                    for identifier in gap_ids:
                        result = await session.execute(
                            select(RequirementGapModel).where(
                                RequirementGapModel.id == identifier,
                                RequirementGapModel.process_id == process_id,
                                RequirementGapModel.deleted_at.is_(None),
                            )
                        )
                        gap = result.scalar_one_or_none()

                        if gap is None:
                            raise RuntimeError(
                                "Persisted analysis run is missing a "
                                "requirement gap record"
                            )

                        persisted_gaps.append(gap)

                else:
                    # Register the execution in the same transaction.
                    analysis_run = RequirementAnalysisRunModel(
                        id=str(uuid4()),
                        process_id=process_id,
                        workflow_run_id=workflow_run_id,
                        result_hash=result_hash,
                        created_at=now,
                        updated_at=now,
                    )
                    session.add(analysis_run)

                    for identifier, item in zip(
                        requirement_ids,
                        normalized_requirements,
                    ):
                        requirement_key = f"REQ-{identifier[:16].upper()}"

                        requirement = RequirementModel(
                            id=identifier,
                            process_id=process_id,
                            requirement_key=requirement_key,
                            title=item["title"],
                            description=item["description"],
                            requirement_type=item["requirement_type"],
                            priority=item["priority"],
                            status="draft",
                            current_version=1,
                            created_at=now,
                            updated_at=now,
                        )

                        version = RequirementVersionModel(
                            id=stable_id(
                                "requirement-version",
                                identifier,
                            ),
                            requirement_id=identifier,
                            version=1,
                            title=item["title"],
                            description=item["description"],
                            acceptance_criteria=item["acceptance_criteria"],
                            source_input_ids=normalized_source_input_ids,
                            change_summary="Initial requirement version",
                            created_at=now,
                            updated_at=now,
                        )

                        session.add(requirement)
                        session.add(version)
                        persisted_requirements.append(requirement)

                    for identifier, item in zip(
                        gap_ids,
                        normalized_gaps,
                    ):
                        gap = RequirementGapModel(
                            id=identifier,
                            process_id=process_id,
                            requirement_id=None,
                            gap_type=item["gap_type"],
                            description=item["description"],
                            impact=item["impact"],
                            question=item["question"],
                            suggested_answers=item["suggested_answers"],
                            severity=item["severity"],
                            status="open",
                            created_at=now,
                            updated_at=now,
                        )

                        session.add(gap)
                        persisted_gaps.append(gap)

                await session.flush()

                for model in [
                    *persisted_requirements,
                    *persisted_gaps,
                ]:
                    await session.refresh(model)
                    session.expunge(model)

        return persisted_requirements, persisted_gaps
