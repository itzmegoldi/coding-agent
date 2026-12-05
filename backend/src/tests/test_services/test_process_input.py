from io import BytesIO
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock
from starlette.datastructures import Headers
import pytest
from fastapi import UploadFile

from src.dto.process_input import ProcessInputStatus
from src.services.process_input import (
    InvalidProcessInputError,
    ProcessInputNotFoundError,
    ProcessInputService,
    ProcessNotFoundError,
)


@pytest.fixture
def process_repository():
    repository = MagicMock()
    repository.get_by_id = AsyncMock(return_value=SimpleNamespace(id="process-123"))
    return repository


@pytest.fixture
def input_repository():
    repository = MagicMock()
    repository.create = AsyncMock()
    repository.get_by_id = AsyncMock()
    repository.list_by_process = AsyncMock()
    repository.update_status = AsyncMock()
    repository.update_storage_key = AsyncMock()
    return repository


@pytest.fixture
def s3_client():
    return MagicMock()


@pytest.fixture
def service(process_repository, input_repository, s3_client):
    return ProcessInputService(
        process_repository=process_repository,
        process_input_repository=input_repository,
        s3_client=s3_client,
    )


def make_input(**overrides):
    data = {
        "id": "input-123",
        "process_id": "process-123",
        "input_type": "prompt",
        "content": "Build a FastAPI application",
        "filename": None,
        "content_type": None,
        "file_size": None,
        "checksum": None,
        "status": "ready",
        "created_at": 1730000000,
        "updated_at": 1730000000,
    }
    data.update(overrides)
    return SimpleNamespace(**data)


@pytest.mark.asyncio
async def test_create_prompt_success(service, input_repository):
    input_repository.create.return_value = make_input()

    result = await service.create_prompt(
        process_id="process-123",
        content="Build a FastAPI application",
    )

    assert result.id == "input-123"
    assert result.input_type == "prompt"
    assert result.status == ProcessInputStatus.READY.value

    input_repository.create.assert_awaited_once_with(
        process_id="process-123",
        input_type="prompt",
        content="Build a FastAPI application",
        status=ProcessInputStatus.READY.value,
    )


@pytest.mark.asyncio
async def test_create_prompt_rejects_empty_content(service, input_repository):
    with pytest.raises(InvalidProcessInputError):
        await service.create_prompt(
            process_id="process-123",
            content="   ",
        )

    input_repository.create.assert_not_awaited()


@pytest.mark.asyncio
async def test_create_prompt_rejects_missing_process(
    service,
    process_repository,
    input_repository,
):
    process_repository.get_by_id.return_value = None

    with pytest.raises(ProcessNotFoundError):
        await service.create_prompt(
            process_id="missing-process",
            content="Build an application",
        )

    input_repository.create.assert_not_awaited()


@pytest.mark.asyncio
async def test_list_inputs_success(service, input_repository):
    input_repository.list_by_process.return_value = [
        make_input(),
        make_input(
            id="input-456",
            content=None,
            input_type="document",
            filename="requirements.pdf",
        ),
    ]

    result = await service.list_inputs("process-123")

    assert len(result) == 2
    assert result[0].id == "input-123"
    assert result[1].filename == "requirements.pdf"

    input_repository.list_by_process.assert_awaited_once_with(process_id="process-123")


@pytest.mark.asyncio
async def test_list_inputs_rejects_missing_process(
    service,
    process_repository,
    input_repository,
):
    process_repository.get_by_id.return_value = None

    with pytest.raises(ProcessNotFoundError):
        await service.list_inputs("missing-process")

    input_repository.list_by_process.assert_not_awaited()


@pytest.mark.asyncio
async def test_get_input_success(service, input_repository):
    input_repository.get_by_id.return_value = make_input()

    result = await service.get_input(
        process_id="process-123",
        input_id="input-123",
    )

    assert result.id == "input-123"

    input_repository.get_by_id.assert_awaited_once_with(
        process_id="process-123",
        input_id="input-123",
    )


@pytest.mark.asyncio
async def test_get_input_not_found(service, input_repository):
    input_repository.get_by_id.return_value = None

    with pytest.raises(ProcessInputNotFoundError):
        await service.get_input(
            process_id="process-123",
            input_id="missing-input",
        )


@pytest.mark.asyncio
async def test_upload_document_success(
    service,
    input_repository,
    s3_client,
):
    pending_input = make_input(
        input_type="document",
        content=None,
        filename="requirements.pdf",
        content_type="application/pdf",
        file_size=12,
        checksum="test-checksum",
        status="pending",
    )

    ready_input = make_input(
        input_type="document",
        content=None,
        filename="requirements.pdf",
        content_type="application/pdf",
        file_size=12,
        checksum="test-checksum",
        status="ready",
    )

    input_repository.create.return_value = pending_input
    input_repository.update_storage_key.return_value = pending_input
    input_repository.update_status.return_value = ready_input

    file = UploadFile(
        filename="requirements.pdf",
        file=BytesIO(b"test document"),
        headers=Headers(
            {
                "content-type": "application/pdf",
            }
        ),
    )

    result = await service.upload_document(
        process_id="process-123",
        file=file,
    )

    assert result.id == "input-123"
    assert result.status == "ready"

    input_repository.create.assert_awaited_once()
    input_repository.update_storage_key.assert_awaited_once()
    input_repository.update_status.assert_awaited_once()

    s3_client.upload_fileobj.assert_called_once()


@pytest.mark.asyncio
async def test_upload_document_rejects_unsupported_file(
    service,
    input_repository,
):
    file = UploadFile(
        filename="malware.exe",
        file=BytesIO(b"test"),
        headers=Headers(
            {
                "content-type": "application/octet-stream",
            }
        ),
    )

    with pytest.raises(InvalidProcessInputError):
        await service.upload_document(
            process_id="process-123",
            file=file,
        )

    input_repository.create.assert_not_awaited()


@pytest.mark.asyncio
async def test_upload_document_rejects_empty_file(
    service,
    input_repository,
):
    file = UploadFile(
        filename="requirements.pdf",
        file=BytesIO(b""),
        headers=Headers(
            {
                "content-type": "application/pdf",
            }
        ),
    )

    with pytest.raises(InvalidProcessInputError):
        await service.upload_document(
            process_id="process-123",
            file=file,
        )

    input_repository.create.assert_not_awaited()


@pytest.mark.asyncio
async def test_upload_document_rejects_file_over_limit(
    service,
    input_repository,
):
    file = UploadFile(
        filename="requirements.pdf",
        file=BytesIO(b"x" * (service.MAX_FILE_SIZE + 1)),
        headers=Headers(
            {
                "content-type": "application/pdf",
            }
        ),
    )

    with pytest.raises(InvalidProcessInputError):
        await service.upload_document(
            process_id="process-123",
            file=file,
        )

    input_repository.create.assert_not_awaited()


@pytest.mark.asyncio
async def test_upload_document_marks_failed_when_s3_fails(
    service,
    input_repository,
    s3_client,
):
    pending_input = make_input(
        input_type="document",
        content=None,
        filename="requirements.pdf",
        content_type="application/pdf",
        file_size=12,
        checksum="test-checksum",
        status="pending",
    )

    input_repository.create.return_value = pending_input
    s3_client.upload_fileobj.side_effect = RuntimeError("S3 unavailable")

    file = UploadFile(
        filename="requirements.pdf",
        file=BytesIO(b"test document"),
        headers=Headers(
            {
                "content-type": "application/pdf",
            }
        ),
    )

    with pytest.raises(RuntimeError, match="S3 unavailable"):
        await service.upload_document(
            process_id="process-123",
            file=file,
        )

    input_repository.update_status.assert_awaited_once_with(
        process_id="process-123",
        input_id="input-123",
        status=ProcessInputStatus.FAILED.value,
    )

    s3_client.delete_object.assert_not_called()


@pytest.mark.asyncio
async def test_upload_document_cleans_up_s3_if_database_update_fails(
    service,
    input_repository,
    s3_client,
):
    pending_input = make_input(
        input_type="document",
        content=None,
        filename="requirements.pdf",
        content_type="application/pdf",
        file_size=12,
        checksum="test-checksum",
        status="pending",
    )

    input_repository.create.return_value = pending_input
    input_repository.update_storage_key.side_effect = RuntimeError(
        "Database update failed"
    )

    file = UploadFile(
        filename="requirements.pdf",
        file=BytesIO(b"test document"),
        headers=Headers(
            {
                "content-type": "application/pdf",
            }
        ),
    )

    with pytest.raises(RuntimeError, match="Database update failed"):
        await service.upload_document(
            process_id="process-123",
            file=file,
        )

    s3_client.delete_object.assert_called_once()
    input_repository.update_status.assert_awaited_once_with(
        process_id="process-123",
        input_id="input-123",
        status=ProcessInputStatus.FAILED.value,
    )
