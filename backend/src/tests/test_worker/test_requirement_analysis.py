import asyncio
import importlib
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from celery.exceptions import Retry
from sqlalchemy.exc import OperationalError
from unittest.mock import AsyncMock
from src.repositories.workflow_stage_execution import LeaseOwnershipError

task_module = importlib.import_module("src.worker.tasks.requirement_analysis")


@pytest.fixture
def workflow_execution_service():
    service = MagicMock()
    service.execute_requirement_analysis = AsyncMock()
    service.fail_requirement_analysis = AsyncMock()
    service.release_requirement_analysis = AsyncMock()
    return service


@pytest.fixture
def mock_services(workflow_execution_service, monkeypatch):
    services = SimpleNamespace(workflow_execution_service=workflow_execution_service)

    monkeypatch.setattr(
        task_module,
        "get_services",
        lambda: services,
    )

    def run_async(coroutine):
        return asyncio.run(coroutine)

    monkeypatch.setattr(task_module, "run_async", run_async)

    return services


@pytest.fixture
def task_request():
    task = task_module.requirement_analysis

    task.push_request(
        id="task-1",
        retries=0,
        called_directly=False,
        is_eager=True,
    )

    yield task

    task.pop_request()


@pytest.fixture
def execution_identity():
    return {
        "workflow_run_id": "run-123",
        "stage_execution_id": "stage-123",
        "task_id": "task-1",
        "generation": 1,
        "attempt": 1,
    }


def create_execution_error(error, identity=None):
    if identity is not None:
        error.workflow_execution_identity = identity
    return error


def test_requirement_analysis_success(
    mock_services,
    workflow_execution_service,
    task_request,
):
    workflow_execution_service.execute_requirement_analysis.return_value = {
        "status": "completed"
    }

    result = task_request.run(
        workflow_run_id="run-123",
        stage_execution_id="stage-123",
        initial_state={"process_id": "process-123"},
        expected_generation=0,
    )

    assert result == {"status": "completed"}

    workflow_execution_service.execute_requirement_analysis.assert_awaited_once()
    workflow_execution_service.fail_requirement_analysis.assert_not_awaited()


def test_requirement_analysis_retries_timeout(
    mock_services,
    task_request,
    execution_identity,
):
    error = create_execution_error(
        TimeoutError("Database timeout"),
        execution_identity,
    )

    mock_services.workflow_execution_service.execute_requirement_analysis.side_effect = (
        error
    )

    with pytest.raises(TimeoutError, match="Database timeout"):
        task_request.run(
            workflow_run_id="run-123",
            stage_execution_id="stage-123",
            initial_state={},
            expected_generation=0,
        )

    mock_services.workflow_execution_service.release_requirement_analysis.assert_awaited_once_with(
        execution_identity=execution_identity,
        initial_state={},
        error="Requirement analysis retry: TimeoutError",
    )


def test_requirement_analysis_retries_database_error(
    mock_services,
    task_request,
    execution_identity,
):
    error = create_execution_error(
        OperationalError("Database unavailable", {}, Exception()),
        execution_identity,
    )

    mock_services.workflow_execution_service.execute_requirement_analysis.side_effect = (
        error
    )

    with pytest.raises(OperationalError):
        task_request.run(
            workflow_run_id="run-123",
            stage_execution_id="stage-123",
            initial_state={},
            expected_generation=0,
        )

    mock_services.workflow_execution_service.release_requirement_analysis.assert_awaited_once_with(
        execution_identity=execution_identity,
        initial_state={},
        error="Requirement analysis retry: OperationalError",
    )


def test_requirement_analysis_permanent_failure(
    mock_services,
    task_request,
    execution_identity,
):
    error = create_execution_error(
        ValueError("Invalid requirement"),
        execution_identity,
    )

    mock_services.workflow_execution_service.execute_requirement_analysis.side_effect = (
        error
    )

    with pytest.raises(ValueError, match="Invalid requirement"):
        task_request.run(
            workflow_run_id="run-123",
            stage_execution_id="stage-123",
            initial_state={},
            expected_generation=0,
        )

    mock_services.workflow_execution_service.fail_requirement_analysis.assert_awaited_once_with(
        execution_identity=execution_identity,
        error="Requirement analysis failed: ValueError",
    )


def test_requirement_analysis_exhausted_retries(
    mock_services,
    execution_identity,
):
    task = task_module.requirement_analysis
    task.push_request(id="task-1", retries=task.max_retries)

    error = create_execution_error(
        TimeoutError("Database timeout"),
        execution_identity,
    )

    mock_services.workflow_execution_service.execute_requirement_analysis.side_effect = (
        error
    )

    try:
        with pytest.raises(TimeoutError, match="Database timeout"):
            task.run(
                workflow_run_id="run-123",
                stage_execution_id="stage-123",
                initial_state={},
                expected_generation=0,
            )
    finally:
        task.pop_request()

    mock_services.workflow_execution_service.fail_requirement_analysis.assert_awaited_once()


def test_requirement_analysis_without_execution_identity(
    mock_services,
    task_request,
):
    error = ValueError("Invalid workflow run")

    mock_services.workflow_execution_service.execute_requirement_analysis.side_effect = (
        error
    )

    with pytest.raises(ValueError, match="Invalid workflow run"):
        task_request.run(
            workflow_run_id="run-123",
            stage_execution_id="stage-123",
            initial_state={},
            expected_generation=0,
        )

    mock_services.workflow_execution_service.fail_requirement_analysis.assert_not_awaited()


def test_requirement_analysis_lease_ownership_error(
    mock_services,
    task_request,
    execution_identity,
):
    error = create_execution_error(
        LeaseOwnershipError("Lease is no longer owned"),
        execution_identity,
    )

    mock_services.workflow_execution_service.execute_requirement_analysis.side_effect = (
        error
    )

    with pytest.raises(LeaseOwnershipError):
        task_request.run(
            workflow_run_id="run-123",
            stage_execution_id="stage-123",
            initial_state={},
            expected_generation=0,
        )

    mock_services.workflow_execution_service.fail_requirement_analysis.assert_not_awaited()


def test_requirement_analysis_does_not_retry_when_lease_release_fails(
    mock_services,
    task_request,
    execution_identity,
):
    error = create_execution_error(
        TimeoutError("Database timeout"),
        execution_identity,
    )

    service = mock_services.workflow_execution_service
    service.execute_requirement_analysis.side_effect = error
    service.release_requirement_analysis.side_effect = RuntimeError(
        "Lease release failed"
    )

    with pytest.raises(TimeoutError, match="Database timeout") as exc:
        task_request.run(
            workflow_run_id="run-123",
            stage_execution_id="stage-123",
            initial_state={},
            expected_generation=0,
        )

    service.release_requirement_analysis.assert_awaited_once()
    service.fail_requirement_analysis.assert_not_awaited()

    assert any(
        "Could not release workflow lease for retry" in note
        for note in exc.value.__notes__
    )
