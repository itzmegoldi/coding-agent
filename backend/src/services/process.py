from src.dto.process import (
    ProcessCreateDTO,
    ProcessResponseDTO,
)
from src.repositories.process import ProcessRepository


class ProcessNotFoundError(Exception):
    """Raised when a process does not exist."""


class ProcessService:

    def __init__(
        self,
        process_repository: ProcessRepository,
    ) -> None:
        self.process_repository = process_repository

    async def create_process(
        self,
        payload: ProcessCreateDTO,
    ) -> ProcessResponseDTO:
        process = await self.process_repository.create(
            name=payload.name,
            description=payload.description,
            process_type=payload.process_type.value,
        )

        return ProcessResponseDTO.model_validate(process)

    async def get_process(
        self,
        process_id: str,
    ) -> ProcessResponseDTO:
        process = await self.process_repository.get_by_id(
            process_id=process_id,
        )

        if process is None:
            raise ProcessNotFoundError(f"Process '{process_id}' was not found")

        return ProcessResponseDTO.model_validate(process)

    async def list_processes(
        self,
        limit: int = 20,
        offset: int = 0,
    ) -> tuple[list[ProcessResponseDTO], int]:
        if not 1 <= limit <= 100:
            raise ValueError("Limit must be between 1 and 100")

        if offset < 0:
            raise ValueError("Offset cannot be negative")

        processes, total = await self.process_repository.list_all(
            limit=limit,
            offset=offset,
        )

        return (
            [ProcessResponseDTO.model_validate(process) for process in processes],
            total,
        )
