from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from src.dto.process import (
    ProcessCreateDTO,
    ProcessStatus,
    ProcessType,
)
from src.services.process import (
    ProcessNotFoundError,
    ProcessService,
)


@pytest.fixture
def process_repository():
    return SimpleNamespace(
        create=AsyncMock(),
        get_by_id=AsyncMock(),
        list_all=AsyncMock(),
    )


@pytest.fixture
def process_service(process_repository):
    return ProcessService(
        process_repository=process_repository,
    )


@pytest.mark.asyncio
async def test_create_process(
    process_service,
    process_repository,
):
    process_repository.create.return_value = SimpleNamespace(
        id="process-123",
        name="Hospital Management",
        description="Hospital application",
        process_type="greenfield",
        status="draft",
        created_at=1000,
        updated_at=1000,
    )

    payload = ProcessCreateDTO(
        name="Hospital Management",
        description="Hospital application",
        process_type=ProcessType.GREENFIELD,
    )

    result = await process_service.create_process(payload)

    assert result.id == "process-123"
    assert result.status == ProcessStatus.DRAFT

    process_repository.create.assert_awaited_once_with(
        name="Hospital Management",
        description="Hospital application",
        process_type="greenfield",
    )


@pytest.mark.asyncio
async def test_get_process_not_found(
    process_service,
    process_repository,
):
    process_repository.get_by_id.return_value = None

    with pytest.raises(ProcessNotFoundError):
        await process_service.get_process("missing-id")


@pytest.mark.asyncio
async def test_list_processes_rejects_invalid_limit(
    process_service,
):
    with pytest.raises(ValueError):
        await process_service.list_processes(limit=101)
