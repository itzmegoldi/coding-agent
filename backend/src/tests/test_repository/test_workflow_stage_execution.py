from unittest.mock import AsyncMock, MagicMock

import pytest

from src.models.workflow_stage_execution import WorkflowStageExecutionModel
from src.repositories.workflow_stage_execution import (
    WorkflowStageExecutionRepository,
    LeaseOwnershipError,
)

from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

from src.models.outbox_event import OutboxEventModel


@pytest.fixture
def db_session():
    session = MagicMock()
    session.__aenter__ = AsyncMock(return_value=session)
    session.__aexit__ = AsyncMock(return_value=False)
    session.flush = AsyncMock()
    session.refresh = AsyncMock()
    session.execute = AsyncMock()

    transaction = MagicMock()
    transaction.__aenter__ = AsyncMock(return_value=transaction)
    transaction.__aexit__ = AsyncMock(return_value=False)
    session.begin.return_value = transaction

    return session


@pytest.fixture
def db_handler(db_session):
    handler = MagicMock()
    handler.get_async_session = AsyncMock(return_value=db_session)
    return handler


@pytest.fixture
def repository(db_handler):
    return WorkflowStageExecutionRepository(db_handler=db_handler)


@pytest.fixture
def stage_execution():
    return WorkflowStageExecutionModel(
        id="stage-123",
        workflow_run_id="workflow-123",
        stage="requirement_analysis",
        status="pending",
        attempt=0,
        created_at=1730000000,
        updated_at=1730000000,
    )


def scalar_result(value):
    result = MagicMock()
    result.scalar_one_or_none.return_value = value
    return result


def list_result(values):
    result = MagicMock()
    result.scalars.return_value.all.return_value = values
    return result


def configure_running_stage(db_session):
    stage = MagicMock()
    stage.id = "stage-1"
    stage.workflow_run_id = "workflow-1"
    stage.status = "running"
    stage.task_id = "task-1"
    stage.lease_token = "lease-token"
    stage.attempt = 3
    stage.generation = 2
    stage.stage = "requirement_analysis"

    workflow_run = MagicMock()
    workflow_run.id = "workflow-1"
    workflow_run.status = "running"
    workflow_run.current_stage = "requirement_analysis"

    stage_result = MagicMock()
    stage_result.scalar_one_or_none.return_value = stage

    run_result = MagicMock()
    run_result.scalar_one_or_none.return_value = workflow_run

    db_session.execute.side_effect = [
        stage_result,
        run_result,
    ]

    return stage, workflow_run


@pytest.mark.asyncio
async def test_create_stage_execution_success(repository, db_session):
    result = await repository.create(
        workflow_run_id="workflow-123",
        stage="requirement_analysis",
    )

    assert isinstance(result, WorkflowStageExecutionModel)
    assert result.workflow_run_id == "workflow-123"
    assert result.stage == "requirement_analysis"
    assert result.status == "pending"
    assert result.attempt == 0
    assert result.id

    db_session.add.assert_called_once_with(result)
    db_session.flush.assert_awaited_once()
    db_session.refresh.assert_awaited_once_with(result)
    db_session.expunge.assert_called_once_with(result)


@pytest.mark.asyncio
async def test_create_stage_execution_database_error(
    repository,
    db_session,
):
    db_session.flush.side_effect = RuntimeError("Database failure")

    with pytest.raises(RuntimeError, match="Database failure"):
        await repository.create(
            workflow_run_id="workflow-123",
            stage="requirement_analysis",
        )

    db_session.expunge.assert_not_called()


@pytest.mark.asyncio
async def test_get_by_id_success(repository, db_session, stage_execution):
    db_session.execute.return_value = scalar_result(stage_execution)

    result = await repository.get_by_id("stage-123")

    assert result is stage_execution
    db_session.expunge.assert_called_once_with(stage_execution)


@pytest.mark.asyncio
async def test_get_by_id_not_found(repository, db_session):
    db_session.execute.return_value = scalar_result(None)

    result = await repository.get_by_id("missing-stage")

    assert result is None
    db_session.expunge.assert_not_called()


@pytest.mark.asyncio
async def test_get_by_workflow_run_and_stage_success(
    repository,
    db_session,
    stage_execution,
):
    db_session.execute.return_value = scalar_result(stage_execution)

    result = await repository.get_by_workflow_run_and_stage(
        workflow_run_id="workflow-123",
        stage="requirement_analysis",
    )

    assert result is stage_execution
    db_session.expunge.assert_called_once_with(stage_execution)


@pytest.mark.asyncio
async def test_get_by_workflow_run_and_stage_not_found(
    repository,
    db_session,
):
    db_session.execute.return_value = scalar_result(None)

    result = await repository.get_by_workflow_run_and_stage(
        workflow_run_id="workflow-123",
        stage="planning",
    )

    assert result is None
    db_session.expunge.assert_not_called()


@pytest.mark.asyncio
async def test_list_by_workflow_run_success(
    repository,
    db_session,
    stage_execution,
):
    db_session.execute.return_value = list_result([stage_execution])

    result = await repository.list_by_workflow_run("workflow-123")

    assert result == [stage_execution]
    db_session.expunge.assert_called_once_with(stage_execution)


@pytest.mark.asyncio
async def test_list_by_workflow_run_empty(repository, db_session):
    db_session.execute.return_value = list_result([])

    result = await repository.list_by_workflow_run("workflow-123")

    assert result == []
    db_session.expunge.assert_not_called()


@pytest.mark.asyncio
async def test_update_status_success(
    repository,
    db_session,
    stage_execution,
):
    db_session.execute.return_value = scalar_result(stage_execution)

    result = await repository.update_status(
        stage_execution_id="stage-123",
        status="running",
        attempt=1,
        task_id="celery-task-123",
    )

    assert result is stage_execution
    assert result.status == "running"
    assert result.attempt == 1
    assert result.task_id == "celery-task-123"
    assert result.started_at is not None
    assert result.updated_at is not None

    db_session.flush.assert_awaited_once()
    db_session.refresh.assert_awaited_once_with(stage_execution)
    db_session.expunge.assert_called_once_with(stage_execution)


@pytest.mark.asyncio
async def test_update_status_completed(
    repository,
    db_session,
    stage_execution,
):
    db_session.execute.return_value = scalar_result(stage_execution)

    result = await repository.update_status(
        stage_execution_id="stage-123",
        status="completed",
    )

    assert result is stage_execution
    assert result.status == "completed"
    assert result.completed_at is not None


@pytest.mark.asyncio
async def test_update_status_failed(
    repository,
    db_session,
    stage_execution,
):
    db_session.execute.return_value = scalar_result(stage_execution)

    result = await repository.update_status(
        stage_execution_id="stage-123",
        status="failed",
        error="Analysis failed",
    )

    assert result is stage_execution
    assert result.status == "failed"
    assert result.error == "Analysis failed"
    assert result.completed_at is not None


@pytest.mark.asyncio
async def test_update_status_not_found(repository, db_session):
    db_session.execute.return_value = scalar_result(None)

    result = await repository.update_status(
        stage_execution_id="missing-stage",
        status="running",
    )

    assert result is None
    db_session.flush.assert_not_awaited()
    db_session.expunge.assert_not_called()


@pytest.mark.asyncio
async def test_update_status_preserves_optional_fields(
    repository,
    db_session,
    stage_execution,
):
    stage_execution.task_id = "existing-task"
    stage_execution.error = "Previous error"

    db_session.execute.return_value = scalar_result(stage_execution)

    result = await repository.update_status(
        stage_execution_id="stage-123",
        status="queued",
    )

    assert result is stage_execution
    assert result.task_id == "existing-task"
    assert result.error == "Previous error"


@pytest.fixture
def repository_setup(db_handler):
    session = MagicMock()

    transaction_context = MagicMock()
    transaction_context.__aenter__ = AsyncMock(return_value=None)
    transaction_context.__aexit__ = AsyncMock(return_value=False)
    session.begin.return_value = transaction_context

    session_context = MagicMock()
    session_context.__aenter__ = AsyncMock(return_value=session)
    session_context.__aexit__ = AsyncMock(return_value=False)

    db_handler.get_async_session.return_value = session_context

    repository = WorkflowStageExecutionRepository(db_handler=db_handler)

    return repository, session


@pytest.fixture
def stage_execution():
    return SimpleNamespace(
        id="stage-1",
        workflow_run_id="workflow-1",
        stage="requirement_analysis",
        status="queued",
        attempt=0,
        generation=0,
        task_id=None,
        lease_token=None,
        lease_expires_at=None,
        heartbeat_at=None,
        started_at=None,
        completed_at=None,
        error=None,
        updated_at=None,
    )


@pytest.fixture
def workflow_run():
    return SimpleNamespace(
        id="workflow-1",
        status="queued",
        current_stage=None,
        heartbeat_at=None,
        lease_expires_at=None,
        started_at=None,
        completed_at=None,
        error=None,
        updated_at=None,
    )


def configure_execute(session, stage, workflow_run):
    stage_result = MagicMock()
    stage_result.scalar_one_or_none.return_value = stage

    run_result = MagicMock()
    run_result.scalar_one_or_none.return_value = workflow_run

    session.execute = AsyncMock(side_effect=[stage_result, run_result])

    session.flush = AsyncMock()


@pytest.mark.asyncio
async def test_acquire_lease_success(
    repository_setup,
    stage_execution,
    workflow_run,
):
    repository, session = repository_setup

    configure_execute(session, stage_execution, workflow_run)

    result = await repository.acquire_lease(
        workflow_run_id="workflow-1",
        stage_execution_id="stage-1",
        task_id="task-1",
        expected_generation=0,
        lease_seconds=60,
    )

    assert stage_execution.status == "running"
    assert stage_execution.generation == 1
    assert stage_execution.task_id == "task-1"
    assert stage_execution.lease_token == result["lease_token"]
    assert stage_execution.lease_expires_at == result["lease_expires_at"]
    assert stage_execution.heartbeat_at is not None
    assert stage_execution.started_at is not None

    assert workflow_run.status == "running"
    assert workflow_run.current_stage == "requirement_analysis"
    assert workflow_run.lease_expires_at == result["lease_expires_at"]

    assert result["generation"] == 1
    assert result["lease_token"]

    session.flush.assert_awaited_once()


@pytest.mark.asyncio
async def test_acquire_lease_increments_generation(
    repository_setup,
    stage_execution,
    workflow_run,
):
    repository, session = repository_setup

    stage_execution.generation = 3

    configure_execute(session, stage_execution, workflow_run)

    result = await repository.acquire_lease(
        workflow_run_id="workflow-1",
        stage_execution_id="stage-1",
        expected_generation=3,
        task_id="task-2",
    )

    assert result["generation"] == 4
    assert stage_execution.generation == 4


@pytest.mark.asyncio
async def test_acquire_lease_rejects_running_stage(
    repository_setup,
    stage_execution,
    workflow_run,
):
    repository, session = repository_setup

    stage_execution.status = "running"

    configure_execute(session, stage_execution, workflow_run)

    with pytest.raises(
        LeaseOwnershipError,
        match="Stage cannot be acquired",
    ):
        await repository.acquire_lease(
            workflow_run_id="workflow-1",
            stage_execution_id="stage-1",
            expected_generation=0,
            task_id="task-2",
        )

    session.flush.assert_not_awaited()


@pytest.mark.asyncio
async def test_renew_lease_success(
    repository_setup,
    stage_execution,
    workflow_run,
):
    repository, session = repository_setup

    stage_execution.status = "running"
    stage_execution.lease_token = "valid-token"
    stage_execution.generation = 1
    stage_execution.lease_expires_at = 9999999999

    workflow_run.status = "running"

    configure_execute(session, stage_execution, workflow_run)

    result = await repository.renew_lease(
        workflow_run_id="workflow-1",
        stage_execution_id="stage-1",
        lease_token="valid-token",
        generation=1,
        lease_seconds=60,
    )

    assert result == stage_execution.lease_expires_at
    assert stage_execution.heartbeat_at is not None
    assert workflow_run.heartbeat_at is not None
    assert stage_execution.lease_expires_at == stage_execution.heartbeat_at + 60

    assert workflow_run.lease_expires_at == stage_execution.lease_expires_at

    session.flush.assert_awaited_once()


@pytest.mark.asyncio
async def test_renew_lease_rejects_expired_lease(
    repository_setup,
    stage_execution,
    workflow_run,
):
    repository, session = repository_setup

    stage_execution.status = "running"
    stage_execution.lease_token = "valid-token"
    stage_execution.generation = 1
    stage_execution.lease_expires_at = 0

    configure_execute(session, stage_execution, workflow_run)

    with pytest.raises(
        LeaseOwnershipError,
        match="no longer owns",
    ):
        await repository.renew_lease(
            workflow_run_id="workflow-1",
            stage_execution_id="stage-1",
            lease_token="valid-token",
            generation=1,
        )

    session.flush.assert_not_awaited()


@pytest.mark.asyncio
async def test_renew_lease_rejects_stale_token(
    repository_setup,
    stage_execution,
    workflow_run,
):
    repository, session = repository_setup

    stage_execution.status = "running"
    stage_execution.lease_token = "new-token"
    stage_execution.generation = 2
    stage_execution.lease_expires_at = 9999999999

    configure_execute(session, stage_execution, workflow_run)

    with pytest.raises(
        LeaseOwnershipError,
        match="no longer owns",
    ):
        await repository.renew_lease(
            workflow_run_id="workflow-1",
            stage_execution_id="stage-1",
            lease_token="old-token",
            generation=1,
        )

    session.flush.assert_not_awaited()


@pytest.mark.asyncio
async def test_complete_stage_success(
    repository_setup,
    stage_execution,
    workflow_run,
):
    repository, session = repository_setup

    stage_execution.status = "running"
    stage_execution.lease_token = "valid-token"
    stage_execution.generation = 1
    stage_execution.lease_expires_at = 9999999999

    workflow_run.status = "running"

    configure_execute(session, stage_execution, workflow_run)

    await repository.complete_stage(
        workflow_run_id="workflow-1",
        stage_execution_id="stage-1",
        lease_token="valid-token",
        generation=1,
    )

    assert stage_execution.status == "completed"
    assert stage_execution.completed_at is not None
    assert stage_execution.lease_token is None
    assert stage_execution.lease_expires_at is None

    assert workflow_run.lease_expires_at is None

    session.flush.assert_awaited_once()


@pytest.mark.asyncio
async def test_complete_stage_rejects_old_worker(
    repository_setup,
    stage_execution,
    workflow_run,
):
    repository, session = repository_setup

    stage_execution.status = "running"
    stage_execution.lease_token = "new-token"
    stage_execution.generation = 2
    stage_execution.lease_expires_at = 9999999999

    configure_execute(session, stage_execution, workflow_run)

    with pytest.raises(
        LeaseOwnershipError,
        match="no longer owns",
    ):
        await repository.complete_stage(
            workflow_run_id="workflow-1",
            stage_execution_id="stage-1",
            lease_token="old-token",
            generation=1,
        )

    assert stage_execution.status == "running"
    session.flush.assert_not_awaited()


@pytest.mark.asyncio
async def test_verify_lease_success(
    repository_setup,
    stage_execution,
    workflow_run,
):
    repository, session = repository_setup

    stage_execution.status = "running"
    stage_execution.lease_token = "valid-token"
    stage_execution.generation = 1
    stage_execution.lease_expires_at = 9999999999

    workflow_run.status = "running"
    workflow_run.current_stage = "requirement_analysis"
    workflow_run.lease_expires_at = 9999999999

    configure_execute(session, stage_execution, workflow_run)

    await repository.verify_lease(
        workflow_run_id="workflow-1",
        stage_execution_id="stage-1",
        lease_token="valid-token",
        generation=1,
    )


@pytest.mark.asyncio
async def test_verify_lease_rejects_stale_token(
    repository_setup,
    stage_execution,
    workflow_run,
):
    repository, session = repository_setup

    stage_execution.status = "running"
    stage_execution.lease_token = "new-token"
    stage_execution.generation = 2
    stage_execution.lease_expires_at = 9999999999

    workflow_run.status = "running"
    workflow_run.current_stage = "requirement_analysis"
    workflow_run.lease_expires_at = 9999999999

    configure_execute(session, stage_execution, workflow_run)

    with pytest.raises(LeaseOwnershipError):
        await repository.verify_lease(
            workflow_run_id="workflow-1",
            stage_execution_id="stage-1",
            lease_token="old-token",
            generation=1,
        )


@pytest.mark.asyncio
async def test_verify_lease_rejects_wrong_workflow_stage(
    repository_setup,
    stage_execution,
    workflow_run,
):
    repository, session = repository_setup

    stage_execution.status = "running"
    stage_execution.lease_token = "valid-token"
    stage_execution.generation = 1
    stage_execution.lease_expires_at = 9999999999

    workflow_run.status = "running"
    workflow_run.current_stage = "planning"
    workflow_run.lease_expires_at = 9999999999

    configure_execute(session, stage_execution, workflow_run)

    with pytest.raises(LeaseOwnershipError):
        await repository.verify_lease(
            workflow_run_id="workflow-1",
            stage_execution_id="stage-1",
            lease_token="valid-token",
            generation=1,
        )


@pytest.mark.asyncio
async def test_fail_queued_stage_success(
    repository_setup,
    stage_execution,
    workflow_run,
):
    repository, session = repository_setup

    stage_execution.status = "queued"
    stage_execution.task_id = "task-1"
    stage_execution.attempt = 3
    stage_execution.generation = 1

    workflow_run.status = "queued"
    workflow_run.current_stage = "requirement_analysis"

    configure_execute(session, stage_execution, workflow_run)

    await repository.fail_queued_stage(
        workflow_run_id="workflow-1",
        stage_execution_id="stage-1",
        task_id="task-1",
        expected_attempt=3,
        expected_generation=1,
        error="Maximum retries exhausted",
    )

    assert stage_execution.status == "failed"
    assert stage_execution.error == "Maximum retries exhausted"
    assert stage_execution.completed_at is not None
    assert stage_execution.heartbeat_at is not None
    assert stage_execution.lease_token is None
    assert stage_execution.lease_expires_at is None

    assert workflow_run.status == "failed"
    assert workflow_run.error == "Maximum retries exhausted"
    assert workflow_run.completed_at is not None
    assert workflow_run.lease_expires_at is None

    session.flush.assert_awaited_once()


@pytest.mark.asyncio
async def test_fail_queued_stage_rejects_wrong_task_id(
    repository_setup,
    stage_execution,
    workflow_run,
):
    repository, session = repository_setup

    stage_execution.status = "queued"
    stage_execution.task_id = "task-1"
    stage_execution.attempt = 3

    workflow_run.status = "queued"
    workflow_run.current_stage = "requirement_analysis"

    configure_execute(session, stage_execution, workflow_run)

    with pytest.raises(LeaseOwnershipError):
        await repository.fail_queued_stage(
            workflow_run_id="workflow-1",
            stage_execution_id="stage-1",
            task_id="different-task",
            expected_attempt=3,
            expected_generation=1,
            error="Maximum retries exhausted",
        )

    assert stage_execution.status == "queued"
    assert workflow_run.status == "queued"
    session.flush.assert_not_awaited()


@pytest.mark.asyncio
async def test_fail_queued_stage_rejects_wrong_attempt(
    repository_setup,
    stage_execution,
    workflow_run,
):
    repository, session = repository_setup

    stage_execution.status = "queued"
    stage_execution.task_id = "task-1"
    stage_execution.attempt = 3

    workflow_run.status = "queued"
    workflow_run.current_stage = "requirement_analysis"

    configure_execute(session, stage_execution, workflow_run)

    with pytest.raises(LeaseOwnershipError):
        await repository.fail_queued_stage(
            workflow_run_id="workflow-1",
            stage_execution_id="stage-1",
            task_id="task-1",
            expected_attempt=4,
            expected_generation=1,
            error="Maximum retries exhausted",
        )

    assert stage_execution.status == "queued"
    assert workflow_run.status == "queued"
    session.flush.assert_not_awaited()


@pytest.mark.asyncio
async def test_fail_queued_stage_rejects_non_queued_stage(
    repository_setup,
    stage_execution,
    workflow_run,
):
    repository, session = repository_setup

    stage_execution.status = "running"
    stage_execution.task_id = "task-1"
    stage_execution.attempt = 3

    workflow_run.status = "running"
    workflow_run.current_stage = "requirement_analysis"

    configure_execute(session, stage_execution, workflow_run)

    with pytest.raises(LeaseOwnershipError):
        await repository.fail_queued_stage(
            workflow_run_id="workflow-1",
            stage_execution_id="stage-1",
            task_id="task-1",
            expected_attempt=3,
            expected_generation=1,
            error="Maximum retries exhausted",
        )

    assert stage_execution.status == "running"
    session.flush.assert_not_awaited()


@pytest.mark.asyncio
async def test_fail_queued_stage_rejects_non_queued_workflow(
    repository_setup,
    stage_execution,
    workflow_run,
):
    repository, session = repository_setup

    stage_execution.status = "queued"
    stage_execution.task_id = "task-1"
    stage_execution.attempt = 3

    workflow_run.status = "running"
    workflow_run.current_stage = "requirement_analysis"

    configure_execute(session, stage_execution, workflow_run)

    with pytest.raises(LeaseOwnershipError):
        await repository.fail_queued_stage(
            workflow_run_id="workflow-1",
            stage_execution_id="stage-1",
            task_id="task-1",
            expected_attempt=3,
            expected_generation=1,
            error="Maximum retries exhausted",
        )

    assert stage_execution.status == "queued"
    assert workflow_run.status == "running"
    session.flush.assert_not_awaited()


@pytest.mark.asyncio
async def test_fail_running_stage_success(repository, db_session):
    stage, workflow_run = configure_running_stage(db_session)

    await repository.fail_running_stage(
        workflow_run_id="workflow-1",
        stage_execution_id="stage-1",
        task_id="task-1",
        lease_token="lease-token",
        expected_attempt=3,
        expected_generation=2,
        error="LLM execution failed",
    )

    assert stage.status == "failed"
    assert stage.error == "LLM execution failed"
    assert stage.lease_token is None
    assert stage.lease_expires_at is None

    assert workflow_run.status == "failed"
    assert workflow_run.error == "LLM execution failed"
    assert workflow_run.lease_expires_at is None

    db_session.flush.assert_awaited_once()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("task_id", "another-task"),
        ("lease_token", "another-token"),
        ("attempt", 4),
        ("generation", 3),
        ("status", "queued"),
    ],
)
async def test_fail_running_stage_rejects_invalid_stage_ownership(
    repository,
    db_session,
    field,
    value,
):
    stage, _ = configure_running_stage(db_session)
    setattr(stage, field, value)

    with pytest.raises(LeaseOwnershipError):
        await repository.fail_running_stage(
            workflow_run_id="workflow-1",
            stage_execution_id="stage-1",
            task_id="task-1",
            lease_token="lease-token",
            expected_attempt=3,
            expected_generation=2,
            error="LLM execution failed",
        )

    db_session.flush.assert_not_awaited()


@pytest.mark.asyncio
async def test_fail_running_stage_rejects_non_running_workflow(
    repository,
    db_session,
):
    stage, workflow_run = configure_running_stage(db_session)
    workflow_run.status = "queued"

    with pytest.raises(LeaseOwnershipError):
        await repository.fail_running_stage(
            workflow_run_id="workflow-1",
            stage_execution_id="stage-1",
            task_id="task-1",
            lease_token="lease-token",
            expected_attempt=3,
            expected_generation=2,
            error="LLM execution failed",
        )

    db_session.flush.assert_not_awaited()


@pytest.mark.asyncio
async def test_release_lease_and_schedule_retry_success(
    repository_setup,
    stage_execution,
    workflow_run,
):
    repository, session = repository_setup

    stage_execution.status = "running"
    stage_execution.lease_token = "valid-token"
    stage_execution.generation = 2
    stage_execution.lease_expires_at = 9999999999

    workflow_run.status = "running"
    workflow_run.current_stage = "requirement_analysis"

    configure_execute(session, stage_execution, workflow_run)

    initial_state = {"process_id": "process-1"}
    error = "Requirement analysis retry: TimeoutError"

    result = await repository.release_lease_and_schedule_retry(
        workflow_run_id="workflow-1",
        stage_execution_id="stage-1",
        lease_token="valid-token",
        generation=2,
        initial_state=initial_state,
        error=error,
    )

    assert result

    # Stage lease is released and stage is queued.
    assert stage_execution.status == "queued"
    assert stage_execution.error == error
    assert stage_execution.lease_token is None
    assert stage_execution.lease_expires_at is None
    assert stage_execution.heartbeat_at is not None
    assert stage_execution.updated_at is not None

    # Workflow run is queued again.
    assert workflow_run.status == "queued"
    assert workflow_run.error == error
    assert workflow_run.lease_expires_at is None
    assert workflow_run.heartbeat_at is not None
    assert workflow_run.updated_at is not None

    # Retry event is persisted in the same transaction.
    session.add.assert_called_once()

    outbox_event = session.add.call_args.args[0]

    assert isinstance(outbox_event, OutboxEventModel)
    assert outbox_event.id == result
    assert outbox_event.event_type == "requirement_analysis"
    assert outbox_event.aggregate_id == "workflow-1"
    assert outbox_event.status == "pending"
    assert outbox_event.attempts == 0
    assert outbox_event.payload == {
        "workflow_run_id": "workflow-1",
        "stage_execution_id": "stage-1",
        "initial_state": initial_state,
        "generation": 2,
    }
    assert outbox_event.deduplication_key == "workflow-stage:stage-1:generation:2"

    session.flush.assert_awaited_once()


@pytest.mark.asyncio
async def test_release_lease_and_schedule_retry_rejects_stale_lease(
    repository_setup,
    stage_execution,
    workflow_run,
):
    repository, session = repository_setup

    stage_execution.status = "running"
    stage_execution.lease_token = "new-token"
    stage_execution.generation = 3
    stage_execution.lease_expires_at = 9999999999

    workflow_run.status = "running"
    workflow_run.current_stage = "requirement_analysis"

    configure_execute(session, stage_execution, workflow_run)

    with pytest.raises(
        LeaseOwnershipError,
        match="no longer owns",
    ):
        await repository.release_lease_and_schedule_retry(
            workflow_run_id="workflow-1",
            stage_execution_id="stage-1",
            lease_token="old-token",
            generation=2,
            initial_state={},
            error="Retry",
        )

    assert stage_execution.status == "running"
    assert workflow_run.status == "running"
    session.add.assert_not_called()
    session.flush.assert_not_awaited()


@pytest.mark.asyncio
async def test_release_lease_and_schedule_retry_rejects_wrong_workflow_stage(
    repository_setup,
    stage_execution,
    workflow_run,
):
    repository, session = repository_setup

    stage_execution.status = "running"
    stage_execution.lease_token = "valid-token"
    stage_execution.generation = 2
    stage_execution.lease_expires_at = 9999999999

    workflow_run.status = "running"
    workflow_run.current_stage = "planning"

    configure_execute(session, stage_execution, workflow_run)

    with pytest.raises(
        LeaseOwnershipError,
        match="no longer owned by this stage",
    ):
        await repository.release_lease_and_schedule_retry(
            workflow_run_id="workflow-1",
            stage_execution_id="stage-1",
            lease_token="valid-token",
            generation=2,
            initial_state={},
            error="Retry",
        )

    assert stage_execution.status == "running"
    assert workflow_run.status == "running"
    session.add.assert_not_called()
    session.flush.assert_not_awaited()


@pytest.mark.asyncio
async def test_acquire_lease_rejects_stale_generation(
    repository_setup,
    stage_execution,
    workflow_run,
):
    repository, session = repository_setup

    stage_execution.generation = 2

    configure_execute(session, stage_execution, workflow_run)

    with pytest.raises(
        LeaseOwnershipError,
        match="Stage generation changed",
    ):
        await repository.acquire_lease(
            workflow_run_id="workflow-1",
            stage_execution_id="stage-1",
            task_id="stale-task",
            expected_generation=1,
        )

    assert stage_execution.generation == 2
    assert stage_execution.status == "queued"
    assert stage_execution.lease_token is None
    assert stage_execution.task_id is None

    assert workflow_run.status == "queued"
    assert workflow_run.lease_expires_at is None
