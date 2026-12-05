from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from src.api.v1 import process_input as process_input_api
from src.dto.process_input import (
    ProcessInputResponseDTO,
)
from src.services.process_input import (
    InvalidProcessInputError,
    ProcessInputNotFoundError,
    ProcessNotFoundError,
)


@pytest.fixture
def process_input_service():
    return MagicMock(
        create_prompt=AsyncMock(),
        upload_document=AsyncMock(),
        list_inputs=AsyncMock(),
        get_input=AsyncMock(),
    )


@pytest.fixture
def client(monkeypatch, process_input_service):
    app = FastAPI()
    app.include_router(
        process_input_api.router,
        prefix="/api/v1",
    )

    services = MagicMock()
    services.process_input_service = process_input_service

    monkeypatch.setattr(
        process_input_api,
        "get_services",
        lambda: services,
    )

    return TestClient(app)


@pytest.fixture
def input_response():
    return ProcessInputResponseDTO(
        id="input-123",
        process_id="process-123",
        input_type="prompt",  # type: ignore
        content="Build a FastAPI application",
        filename=None,
        content_type=None,
        file_size=None,
        checksum=None,
        status="ready",  # type: ignore
        created_at=1730000000,
        updated_at=1730000000,
    )


def test_create_prompt_success(
    client,
    process_input_service,
    input_response,
):
    process_input_service.create_prompt.return_value = input_response

    response = client.post(
        "/api/v1/processes/process-123/inputs/prompt",
        json={"content": "Build a FastAPI application"},
    )

    assert response.status_code == 201
    assert response.json()["id"] == "input-123"

    process_input_service.create_prompt.assert_awaited_once_with(
        process_id="process-123",
        content="Build a FastAPI application",
    )


def test_create_prompt_process_not_found(
    client,
    process_input_service,
):
    process_input_service.create_prompt.side_effect = ProcessNotFoundError(
        "Process not found"
    )

    response = client.post(
        "/api/v1/processes/missing/inputs/prompt",
        json={"content": "Build an application"},
    )

    assert response.status_code == 404


def test_create_prompt_invalid_content(
    client,
    process_input_service,
):
    process_input_service.create_prompt.side_effect = InvalidProcessInputError(
        "Prompt content cannot be empty"
    )

    response = client.post(
        "/api/v1/processes/process-123/inputs/prompt",
        json={"content": "   "},
    )

    assert response.status_code == 422


def test_upload_document_success(
    client,
    process_input_service,
    input_response,
):
    document_response = input_response.model_copy(
        update={
            "input_type": "document",
            "content": None,
            "filename": "requirements.pdf",
            "content_type": "application/pdf",
            "file_size": 12,
            "checksum": "test-checksum",
        }
    )

    process_input_service.upload_document.return_value = document_response

    response = client.post(
        "/api/v1/processes/process-123/inputs/documents",
        files={
            "file": (
                "requirements.pdf",
                b"test document",
                "application/pdf",
            )
        },
    )

    assert response.status_code == 201
    assert response.json()["filename"] == "requirements.pdf"

    process_input_service.upload_document.assert_awaited_once()


def test_upload_document_invalid_file(
    client,
    process_input_service,
):
    process_input_service.upload_document.side_effect = InvalidProcessInputError(
        "Unsupported file type"
    )

    response = client.post(
        "/api/v1/processes/process-123/inputs/documents",
        files={
            "file": (
                "malware.exe",
                b"test",
                "application/octet-stream",
            )
        },
    )

    assert response.status_code == 422


def test_upload_document_process_not_found(
    client,
    process_input_service,
):
    process_input_service.upload_document.side_effect = ProcessNotFoundError(
        "Process not found"
    )

    response = client.post(
        "/api/v1/processes/missing/inputs/documents",
        files={
            "file": (
                "requirements.pdf",
                b"test",
                "application/pdf",
            )
        },
    )

    assert response.status_code == 404


def test_list_inputs_success(
    client,
    process_input_service,
    input_response,
):
    process_input_service.list_inputs.return_value = [input_response]

    response = client.get("/api/v1/processes/process-123/inputs")

    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["id"] == "input-123"


def test_list_inputs_process_not_found(
    client,
    process_input_service,
):
    process_input_service.list_inputs.side_effect = ProcessNotFoundError(
        "Process not found"
    )

    response = client.get("/api/v1/processes/missing/inputs")

    assert response.status_code == 404


def test_get_input_success(
    client,
    process_input_service,
    input_response,
):
    process_input_service.get_input.return_value = input_response

    response = client.get("/api/v1/processes/process-123/inputs/input-123")

    assert response.status_code == 200
    assert response.json()["id"] == "input-123"

    process_input_service.get_input.assert_awaited_once_with(
        process_id="process-123",
        input_id="input-123",
    )


def test_get_input_not_found(
    client,
    process_input_service,
):
    process_input_service.get_input.side_effect = ProcessInputNotFoundError(
        "Input not found"
    )

    response = client.get("/api/v1/processes/process-123/inputs/missing")

    assert response.status_code == 404


def test_get_input_process_not_found(
    client,
    process_input_service,
):
    process_input_service.get_input.side_effect = ProcessNotFoundError(
        "Process not found"
    )

    response = client.get("/api/v1/processes/missing/inputs/input-123")

    assert response.status_code == 404
