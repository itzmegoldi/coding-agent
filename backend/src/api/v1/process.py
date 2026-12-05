from fastapi import APIRouter, HTTPException, Query, status

from src.builder import get_services
from src.dto.process import (
    ProcessCreateDTO,
    ProcessResponseDTO,
)
from src.services.process import ProcessNotFoundError
from src.dto.common import PaginatedResponseDTO
from typing import Annotated
from fastapi import Depends
from src.services.process import ProcessService

router = APIRouter(
    prefix="/processes",
    tags=["Processes"],
)


def get_process_service() -> ProcessService:
    return get_services().process_service


PROCESSSERVICEDEP = Annotated[ProcessService, Depends(get_process_service)]


@router.post(
    "",
    response_model=ProcessResponseDTO,
    status_code=status.HTTP_201_CREATED,
)
async def create_process(
    payload: ProcessCreateDTO, service: PROCESSSERVICEDEP
) -> ProcessResponseDTO:
    return await service.create_process(
        payload=payload,
    )


@router.get(
    "/{process_id}",
    response_model=ProcessResponseDTO,
)
async def get_process(
    process_id: str,
    service: PROCESSSERVICEDEP,
) -> ProcessResponseDTO:
    try:
        return await service.get_process(
            process_id=process_id,
        )
    except ProcessNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Process not found",
        ) from exc


@router.get(
    "",
    response_model=PaginatedResponseDTO[ProcessResponseDTO],
    status_code=status.HTTP_200_OK,
)
async def list_processes(
    service: PROCESSSERVICEDEP,
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
) -> PaginatedResponseDTO[ProcessResponseDTO]:
    processes, total = await service.list_processes(
        limit=limit,
        offset=offset,
    )

    return PaginatedResponseDTO(
        items=processes,
        total=total,
        limit=limit,
        offset=offset,
    )
