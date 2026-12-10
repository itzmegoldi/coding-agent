from src.dto.requirement import (
    RequirementCreateDTO,
    RequirementDetailResponseDTO,
    RequirementGapCreateDTO,
    RequirementGapResponseDTO,
    RequirementListResponseDTO,
    RequirementResponseDTO,
    RequirementRevisionCreateDTO,
    RequirementStatus,
    RequirementVersionResponseDTO,
)
from src.repositories.process import ProcessRepository
from src.repositories.requirement import (
    AnalysisResultConflictError,
    RequirementRepository,
)
from src.workflow.schemas.requirement import RequirementAnalysisResult


class RequirementAnalysisConflictError(Exception):
    """Raised when an analysis execution has conflicting results."""


class ProcessNotFoundError(Exception):
    pass


class RequirementNotFoundError(Exception):
    pass


class RequirementAlreadyExistsError(Exception):
    pass


class InvalidRequirementError(Exception):
    pass


class RequirementService:

    def __init__(
        self,
        process_repository: ProcessRepository,
        requirement_repository: RequirementRepository,
    ) -> None:
        self.process_repository = process_repository
        self.requirement_repository = requirement_repository

    async def create_requirement(
        self,
        process_id: str,
        data: RequirementCreateDTO,
    ) -> RequirementResponseDTO:
        process = await self.process_repository.get_by_id(process_id)

        if process is None:
            raise ProcessNotFoundError("Process not found")

        existing = await self.requirement_repository.get_by_key(
            process_id=process_id,
            requirement_key=data.requirement_key,
        )

        if existing is not None:
            raise RequirementAlreadyExistsError("Requirement key already exists")

        requirement = await self.requirement_repository.create(
            process_id=process_id,
            requirement_key=data.requirement_key,
            title=data.title,
            description=data.description,
            requirement_type=data.requirement_type.value,
            priority=data.priority.value,
            acceptance_criteria=data.acceptance_criteria,
            source_input_ids=data.source_input_ids,
        )

        return RequirementResponseDTO.model_validate(requirement)

    async def get_requirement(
        self,
        process_id: str,
        requirement_id: str,
    ) -> RequirementDetailResponseDTO:
        process = await self.process_repository.get_by_id(process_id)

        if process is None:
            raise ProcessNotFoundError("Process not found")

        requirement = await self.requirement_repository.get_by_id(
            process_id=process_id,
            requirement_id=requirement_id,
        )

        if requirement is None:
            raise RequirementNotFoundError("Requirement not found")

        versions = await self.requirement_repository.get_versions(
            requirement_id=requirement_id,
        )

        return RequirementDetailResponseDTO(
            **RequirementResponseDTO.model_validate(requirement).model_dump(),
            versions=[
                RequirementVersionResponseDTO.model_validate(version)
                for version in versions
            ],
        )

    async def list_requirements(
        self,
        process_id: str,
        limit: int = 50,
        offset: int = 0,
    ) -> RequirementListResponseDTO:
        process = await self.process_repository.get_by_id(process_id)

        if process is None:
            raise ProcessNotFoundError("Process not found")

        requirements, total = await self.requirement_repository.list_by_process(
            process_id=process_id,
            limit=limit,
            offset=offset,
        )

        return RequirementListResponseDTO(
            items=[
                RequirementResponseDTO.model_validate(requirement)
                for requirement in requirements
            ],
            total=total,
            limit=limit,
            offset=offset,
        )

    async def revise_requirement(
        self,
        process_id: str,
        requirement_id: str,
        data: RequirementRevisionCreateDTO,
    ) -> RequirementResponseDTO:
        process = await self.process_repository.get_by_id(process_id)

        if process is None:
            raise ProcessNotFoundError("Process not found")

        requirement = await self.requirement_repository.get_by_id(
            process_id=process_id,
            requirement_id=requirement_id,
        )

        if requirement is None:
            raise RequirementNotFoundError("Requirement not found")

        revised = await self.requirement_repository.create_revision(
            requirement_id=requirement_id,
            title=data.title,
            description=data.description,
            acceptance_criteria=data.acceptance_criteria,
            source_input_ids=data.source_input_ids,
            change_summary=data.change_summary,
        )

        if revised is None:
            raise RequirementNotFoundError("Requirement not found")

        return RequirementResponseDTO.model_validate(revised)

    async def update_requirement_status(
        self,
        process_id: str,
        requirement_id: str,
        status: RequirementStatus,
    ) -> RequirementResponseDTO:
        process = await self.process_repository.get_by_id(process_id)

        if process is None:
            raise ProcessNotFoundError("Process not found")

        requirement = await self.requirement_repository.get_by_id(
            process_id=process_id,
            requirement_id=requirement_id,
        )

        if requirement is None:
            raise RequirementNotFoundError("Requirement not found")

        updated = await self.requirement_repository.update_status(
            requirement_id=requirement_id,
            status=status.value,
        )

        if updated is None:
            raise RequirementNotFoundError("Requirement not found")

        return RequirementResponseDTO.model_validate(updated)

    async def create_gap(
        self,
        process_id: str,
        data: RequirementGapCreateDTO,
    ) -> RequirementGapResponseDTO:
        process = await self.process_repository.get_by_id(process_id)

        if process is None:
            raise ProcessNotFoundError("Process not found")

        if data.requirement_id is not None:
            requirement = await self.requirement_repository.get_by_id(
                process_id=process_id,
                requirement_id=data.requirement_id,
            )

            if requirement is None:
                raise RequirementNotFoundError("Requirement not found")

        gap = await self.requirement_repository.create_gap(
            process_id=process_id,
            requirement_id=data.requirement_id,
            gap_type=data.gap_type.value,
            description=data.description,
            impact=data.impact,
            question=data.question,
            suggested_answers=data.suggested_answers,
            severity=data.severity.value,
        )

        return RequirementGapResponseDTO.model_validate(gap)

    async def list_gaps(
        self,
        process_id: str,
        requirement_id: str | None = None,
    ) -> list[RequirementGapResponseDTO]:
        process = await self.process_repository.get_by_id(process_id)

        if process is None:
            raise ProcessNotFoundError("Process not found")

        if requirement_id is not None:
            requirement = await self.requirement_repository.get_by_id(
                process_id=process_id,
                requirement_id=requirement_id,
            )

            if requirement is None:
                raise RequirementNotFoundError("Requirement not found")

        gaps = await self.requirement_repository.list_gaps(
            process_id=process_id,
            requirement_id=requirement_id,
        )

        return [RequirementGapResponseDTO.model_validate(gap) for gap in gaps]

    async def resolve_gap(
        self,
        process_id: str,
        gap_id: str,
        resolution: str,
        status: str = "resolved",
    ) -> RequirementGapResponseDTO:
        process = await self.process_repository.get_by_id(process_id)

        if process is None:
            raise ProcessNotFoundError("Process not found")

        if status not in ("resolved", "waived"):
            raise InvalidRequirementError("Invalid gap status")

        gap = await self.requirement_repository.resolve_gap(
            process_id=process_id,
            gap_id=gap_id,
            resolution=resolution,
            status=status,
        )

        if gap is None:
            raise InvalidRequirementError("Requirement gap not found")

        return RequirementGapResponseDTO.model_validate(gap)

    async def persist_analysis_result(
        self,
        process_id: str,
        workflow_run_id: str,
        analysis: RequirementAnalysisResult,
        source_input_ids: list[str],
    ) -> tuple[
        list[RequirementResponseDTO],
        list[RequirementGapResponseDTO],
    ]:
        process = await self.process_repository.get_by_id(process_id)

        if process is None:
            raise ProcessNotFoundError("Process not found")

        category_mapping = {
            "functional": "functional",
            "non_functional": "non_functional",
            "technical": "constraint",
            "business": "business_rule",
        }

        requirements = []

        for item in analysis.requirements:
            acceptance_criteria = [
                (
                    f"{criterion.description} "
                    f"(Verification: {criterion.verification_method})"
                    if criterion.verification_method
                    else criterion.description
                )
                for criterion in item.acceptance_criteria
            ]

            requirements.append(
                {
                    "title": item.title,
                    "description": item.description,
                    "requirement_type": category_mapping[item.category],
                    "priority": item.priority,
                    "acceptance_criteria": acceptance_criteria,
                }
            )

        gaps = [
            {
                "gap_type": gap.gap_type,
                "description": gap.description,
                "impact": gap.impact,
                "question": gap.question,
                "suggested_answers": gap.suggested_answers,
                "severity": gap.severity,
            }
            for gap in analysis.gaps
        ]

        try:
            persisted_requirements, persisted_gaps = (
                await self.requirement_repository.persist_analysis_result(
                    process_id=process_id,
                    workflow_run_id=workflow_run_id,
                    requirements=requirements,
                    gaps=gaps,
                    source_input_ids=source_input_ids,
                )
            )
        except AnalysisResultConflictError as exc:
            raise RequirementAnalysisConflictError(
                "Analysis execution already exists with different results"
            ) from exc

        return (
            [
                RequirementResponseDTO.model_validate(item)
                for item in persisted_requirements
            ],
            [RequirementGapResponseDTO.model_validate(item) for item in persisted_gaps],
        )
