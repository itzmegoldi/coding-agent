from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from src.api.v1 import process as process_api
from src.dto.process import (
    ProcessResponseDTO,
    ProcessStatus,
    ProcessType,
)
from src.services.process import ProcessNotFoundError


@pytest.fixture
def process_service():
    return MagicMock(
        create_process=AsyncMock(),
        get_process=AsyncMock(),
        list_processes=AsyncMock(),
    )


@pytest.fixture
def client(monkeypatch, process_service):
    app = FastAPI()
    app.include_router(process_api.router, prefix="/api/v1")

    services = MagicMock()
    services.process_service = process_service

    monkeypatch.setattr(
        process_api,
        "get_services",
        lambda: services,
    )

    return TestClient(app)


@pytest.fixture
def process_response():
    return ProcessResponseDTO(
        id="process-123",
        name="Agentify",
        description="AI application generator",
        process_type=ProcessType.GREENFIELD,
        status=ProcessStatus.DRAFT,
        created_at=1730000000,
        updated_at=1730000000,
    )


# -------------------------
# CREATE PROCESS
# -------------------------


def test_create_process_success(
    client,
    process_service,
    process_response,
):
    process_service.create_process.return_value = process_response

    response = client.post(
        "/api/v1/processes",
        json={
            "name": "Agentify",
            "description": "AI application generator",
            "process_type": "greenfield",
        },
    )

    assert response.status_code == 201
    assert response.json()["id"] == "process-123"
    assert response.json()["status"] == "draft"

    process_service.create_process.assert_awaited_once()


def test_create_process_existing_repository(
    client,
    process_service,
    process_response,
):
    existing_response = process_response.model_copy(
        update={
            "process_type": ProcessType.EXISTING_REPOSITORY,
        }
    )
    process_service.create_process.return_value = existing_response

    response = client.post(
        "/api/v1/processes",
        json={
            "name": "Existing Application",
            "process_type": "existing_repository",
        },
    )

    assert response.status_code == 201
    assert response.json()["process_type"] == "existing_repository"


def test_create_process_invalid_payload(client, process_service):
    response = client.post(
        "/api/v1/processes",
        json={
            "name": "",
            "process_type": "invalid_type",
        },
    )

    assert response.status_code == 422
    process_service.create_process.assert_not_awaited()


def test_create_process_missing_name(client, process_service):
    response = client.post(
        "/api/v1/processes",
        json={
            "process_type": "greenfield",
        },
    )

    assert response.status_code == 422
    process_service.create_process.assert_not_awaited()


# -------------------------
# GET PROCESS
# -------------------------


def test_get_process_success(
    client,
    process_service,
    process_response,
):
    process_service.get_process.return_value = process_response

    response = client.get("/api/v1/processes/process-123")

    assert response.status_code == 200
    assert response.json()["id"] == "process-123"
    assert response.json()["name"] == "Agentify"

    process_service.get_process.assert_awaited_once_with(process_id="process-123")


def test_get_process_not_found(client, process_service):
    process_service.get_process.side_effect = ProcessNotFoundError("Process not found")

    response = client.get("/api/v1/processes/missing-process")

    assert response.status_code == 404


# -------------------------
# LIST PROCESSES
# -------------------------


def test_list_processes_success(
    client,
    process_service,
    process_response,
):
    process_service.list_processes.return_value = (
        [process_response],
        1,
    )

    response = client.get("/api/v1/processes?limit=20&offset=0")

    assert response.status_code == 200

    body = response.json()

    assert body["total"] == 1
    assert body["limit"] == 20
    assert body["offset"] == 0
    assert len(body["items"]) == 1
    assert body["items"][0]["id"] == "process-123"

    process_service.list_processes.assert_awaited_once_with(
        limit=20,
        offset=0,
    )


def test_list_processes_empty(
    client,
    process_service,
):
    process_service.list_processes.return_value = ([], 0)

    response = client.get("/api/v1/processes")

    assert response.status_code == 200

    body = response.json()

    assert body["items"] == []
    assert body["total"] == 0


def test_list_processes_invalid_limit(client, process_service):
    response = client.get("/api/v1/processes?limit=500&offset=0")

    assert response.status_code == 422
    process_service.list_processes.assert_not_awaited()


def test_list_processes_negative_offset(client, process_service):
    response = client.get("/api/v1/processes?limit=20&offset=-1")

    assert response.status_code == 422
    process_service.list_processes.assert_not_awaited()
