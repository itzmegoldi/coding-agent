from unittest.mock import AsyncMock
import asyncio
import pytest
from src.repositories.workflow_stage_execution import LeaseOwnershipError
from src.services.workflow_execution import WorkflowExecutionService


@pytest.mark.asyncio
async def test_execute_requirement_analysis_success():
    workflow_service = AsyncMock()
    workflow_service.execute_requirement_analysis.return_value = {"status": "completed"}

    repository = AsyncMock()
    repository.acquire_lease.return_value = {
        "lease_token": "test-token",
        "generation": 1,
        "lease_expires_at": 9999999999,
        "attempt": 1,
    }

    service = WorkflowExecutionService(
        workflow_service=workflow_service,
        workflow_stage_execution_repository=repository,
    )

    result = await service.execute_requirement_analysis(
        workflow_run_id="workflow-1",
        stage_execution_id="stage-1",
        task_id="task-1",
        initial_state={"process_id": "process-1"},
        lease_seconds=60,
        heartbeat_interval=15,
        expected_generation=0,
    )

    assert result == {"status": "completed"}

    repository.acquire_lease.assert_awaited_once()
    workflow_service.execute_requirement_analysis.assert_awaited_once()

    repository.complete_stage.assert_awaited_once_with(
        workflow_run_id="workflow-1",
        stage_execution_id="stage-1",
        lease_token="test-token",
        generation=1,
    )


@pytest.mark.asyncio
async def test_execute_requirement_analysis_rejects_invalid_heartbeat():
    service = WorkflowExecutionService(
        workflow_service=AsyncMock(),
        workflow_stage_execution_repository=AsyncMock(),
    )

    with pytest.raises(ValueError):
        await service.execute_requirement_analysis(
            workflow_run_id="workflow-1",
            stage_execution_id="stage-1",
            task_id="task-1",
            initial_state={"process_id": "process-1"},
            lease_seconds=60,
            heartbeat_interval=60,
            expected_generation=0,
        )


@pytest.mark.asyncio
async def test_execution_failure_releases_lease():
    workflow_service = AsyncMock()
    workflow_service.execute_requirement_analysis.side_effect = RuntimeError(
        "LLM execution failed"
    )

    repository = AsyncMock()
    repository.acquire_lease.return_value = {
        "lease_token": "test-token",
        "generation": 1,
        "lease_expires_at": 9999999999,
        "attempt": 1,
    }

    service = WorkflowExecutionService(workflow_service, repository)

    with pytest.raises(RuntimeError, match="LLM execution failed"):
        await service.execute_requirement_analysis(
            workflow_run_id="workflow-1",
            stage_execution_id="stage-1",
            task_id="task-1",
            initial_state={"process_id": "process-1"},
            expected_generation=0,
        )

    repository.release_lease.assert_not_awaited()

    repository.complete_stage.assert_not_awaited()


@pytest.mark.asyncio
async def test_heartbeat_failure_releases_lease():
    workflow_cancelled = asyncio.Event()

    async def blocking_execution(**kwargs):
        try:
            await asyncio.Event().wait()
        except asyncio.CancelledError:
            workflow_cancelled.set()
            raise

    workflow_service = AsyncMock()
    workflow_service.execute_requirement_analysis.side_effect = blocking_execution

    repository = AsyncMock()
    repository.acquire_lease.return_value = {
        "lease_token": "test-token",
        "generation": 1,
        "lease_expires_at": 9999999999,
        "attempt": 1,
    }

    service = WorkflowExecutionService(
        workflow_service,
        repository,
    )

    service._maintain_lease = AsyncMock(side_effect=RuntimeError("Heartbeat failed"))

    with pytest.raises(RuntimeError, match="Heartbeat failed"):
        await service.execute_requirement_analysis(
            workflow_run_id="workflow-1",
            stage_execution_id="stage-1",
            task_id="task-1",
            initial_state={"process_id": "process-1"},
            expected_generation=0,
        )

    assert workflow_cancelled.is_set()

    repository.release_lease.assert_not_awaited()
    repository.complete_stage.assert_not_awaited()


@pytest.mark.asyncio
async def test_execution_failure_does_not_release_lease():
    workflow_service = AsyncMock()
    workflow_service.execute_requirement_analysis.side_effect = RuntimeError(
        "Original execution error"
    )

    repository = AsyncMock()
    repository.acquire_lease.return_value = {
        "lease_token": "test-token",
        "generation": 1,
        "lease_expires_at": 9999999999,
        "attempt": 1,
    }

    service = WorkflowExecutionService(workflow_service, repository)

    with pytest.raises(RuntimeError, match="Original execution error"):
        await service.execute_requirement_analysis(
            workflow_run_id="workflow-1",
            stage_execution_id="stage-1",
            task_id="task-1",
            initial_state={"process_id": "process-1"},
            expected_generation=0,
        )

    repository.release_lease.assert_not_awaited()
    repository.complete_stage.assert_not_awaited()


@pytest.mark.asyncio
async def test_execution_failure_does_not_attempt_lease_release():
    workflow_service = AsyncMock()
    workflow_service.execute_requirement_analysis.side_effect = RuntimeError(
        "Original execution error"
    )

    repository = AsyncMock()
    repository.acquire_lease.return_value = {
        "lease_token": "test-token",
        "generation": 1,
        "lease_expires_at": 9999999999,
        "attempt": 1,
    }
    service = WorkflowExecutionService(workflow_service, repository)

    with pytest.raises(RuntimeError, match="Original execution error") as exc:
        await service.execute_requirement_analysis(
            workflow_run_id="workflow-1",
            stage_execution_id="stage-1",
            task_id="task-1",
            initial_state={"process_id": "process-1"},
            expected_generation=0,
        )

    repository.release_lease.assert_not_awaited()
    repository.complete_stage.assert_not_awaited()


@pytest.mark.asyncio
async def test_execution_failure_preserves_execution_identity():
    workflow_service = AsyncMock()
    workflow_service.execute_requirement_analysis.side_effect = RuntimeError(
        "LLM execution failed"
    )

    repository = AsyncMock()
    repository.acquire_lease.return_value = {
        "lease_token": "test-token",
        "generation": 2,
        "attempt": 3,
        "lease_expires_at": 9999999999,
    }

    service = WorkflowExecutionService(workflow_service, repository)

    with pytest.raises(RuntimeError) as exc:
        await service.execute_requirement_analysis(
            workflow_run_id="workflow-1",
            stage_execution_id="stage-1",
            task_id="task-1",
            initial_state={"process_id": "process-1"},
            expected_generation=2,
        )

    assert exc.value.workflow_execution_identity == {
        "workflow_run_id": "workflow-1",
        "stage_execution_id": "stage-1",
        "task_id": "task-1",
        "lease_token": "test-token",
        "generation": 2,
        "attempt": 3,
    }


@pytest.mark.asyncio
async def test_fail_requirement_analysis_delegates_to_repository():
    repository = AsyncMock()

    service = WorkflowExecutionService(
        workflow_service=AsyncMock(),
        workflow_stage_execution_repository=repository,
    )

    execution_identity = {
        "workflow_run_id": "workflow-1",
        "stage_execution_id": "stage-1",
        "task_id": "task-1",
        "lease_token": "test-token",
        "attempt": 1,
        "generation": 1,
    }

    await service.fail_requirement_analysis(
        execution_identity=execution_identity,
        error="Maximum retries exhausted",
    )

    repository.fail_running_stage.assert_awaited_once_with(
        workflow_run_id="workflow-1",
        stage_execution_id="stage-1",
        task_id="task-1",
        lease_token="test-token",
        expected_attempt=1,
        expected_generation=1,
        error="Maximum retries exhausted",
    )


@pytest.mark.asyncio
async def test_fail_requirement_analysis_propagates_ownership_error():
    repository = AsyncMock()
    repository.fail_running_stage.side_effect = LeaseOwnershipError(
        "Execution ownership changed"
    )

    service = WorkflowExecutionService(
        workflow_service=AsyncMock(),
        workflow_stage_execution_repository=repository,
    )

    with pytest.raises(LeaseOwnershipError):
        await service.fail_requirement_analysis(
            execution_identity={
                "workflow_run_id": "workflow-1",
                "stage_execution_id": "stage-1",
                "task_id": "task-1",
                "lease_token": "test-token",
                "generation": 2,
                "attempt": 3,
            },
            error="Maximum retries exhausted",
        )


@pytest.mark.asyncio
async def test_release_requirement_analysis_delegates_to_repository():
    repository = AsyncMock()

    service = WorkflowExecutionService(
        workflow_service=AsyncMock(),
        workflow_stage_execution_repository=repository,
    )
    initial_state = {"process_id": "process-1"}

    execution_identity = {
        "workflow_run_id": "workflow-1",
        "stage_execution_id": "stage-1",
        "task_id": "task-1",
        "lease_token": "test-token",
        "attempt": 1,
        "generation": 2,
    }

    await service.release_requirement_analysis(
        execution_identity=execution_identity,
        initial_state=initial_state,
        error="Requirement analysis retry: TimeoutError",
    )

    repository.release_lease_and_schedule_retry.assert_awaited_once_with(
        workflow_run_id="workflow-1",
        stage_execution_id="stage-1",
        lease_token="test-token",
        generation=2,
        initial_state=initial_state,
        error="Requirement analysis retry: TimeoutError",
    )


@pytest.mark.asyncio
async def test_release_requirement_analysis_propagates_ownership_error():
    repository = AsyncMock()
    repository.release_lease_and_schedule_retry.side_effect = LeaseOwnershipError(
        "Lease ownership changed"
    )

    service = WorkflowExecutionService(
        workflow_service=AsyncMock(),
        workflow_stage_execution_repository=repository,
    )

    execution_identity = {
        "workflow_run_id": "workflow-1",
        "stage_execution_id": "stage-1",
        "task_id": "task-1",
        "lease_token": "test-token",
        "attempt": 1,
        "generation": 2,
        "expected_generation": 0,
    }

    with pytest.raises(LeaseOwnershipError):
        await service.release_requirement_analysis(
            execution_identity=execution_identity,
            initial_state={"process_id": "process-1"},
            error="Retry requested",
        )
