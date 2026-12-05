from fastapi import APIRouter, File, HTTPException, UploadFile, status

from src.builder import get_services
from src.dto.process_input import (
    ProcessInputResponseDTO,
    ProcessPromptCreateDTO,
)
from src.services.process_input import (
    InvalidProcessInputError,
    ProcessInputNotFoundError,
    ProcessInputService,
    ProcessNotFoundError,
)
from typing import Annotated
from fastapi import Depends

router = APIRouter(
    prefix="/processes/{process_id}/inputs",
    tags=["Process Inputs"],
)


def get_process_input_service() -> ProcessInputService:
    return get_services().process_input_service


SERVICEDEP = Annotated[ProcessInputService, Depends(get_process_input_service)]


@router.post(
    "/prompt",
    response_model=ProcessInputResponseDTO,
    status_code=status.HTTP_201_CREATED,
)
async def create_prompt(
    process_id: str,
    payload: ProcessPromptCreateDTO,
    service: SERVICEDEP,
):

    try:
        return await service.create_prompt(
            process_id=process_id,
            content=payload.content,
        )
    except ProcessNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except InvalidProcessInputError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc


@router.post(
    "/documents",
    response_model=ProcessInputResponseDTO,
    status_code=status.HTTP_201_CREATED,
)
async def upload_document(
    service: SERVICEDEP,
    process_id: str,
    file: UploadFile = File(...),
):
    """Upload a document to the process"""

    try:
        return await service.upload_document(
            process_id=process_id,
            file=file,
        )
    except ProcessNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except ProcessInputNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to persist uploaded document",
        ) from exc
    except InvalidProcessInputError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc
    finally:
        await file.close()


@router.get(
    "",
    response_model=list[ProcessInputResponseDTO],
)
async def list_process_inputs(process_id: str, service: SERVICEDEP):
    try:
        return await service.list_inputs(process_id=process_id)
    except ProcessNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc


@router.get(
    "/{input_id}",
    response_model=ProcessInputResponseDTO,
)
async def get_process_input(
    process_id: str,
    input_id: str,
    service: SERVICEDEP,
):

    try:
        return await service.get_input(
            process_id=process_id,
            input_id=input_id,
        )
    except ProcessNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except ProcessInputNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Process input not found",
        ) from exc
