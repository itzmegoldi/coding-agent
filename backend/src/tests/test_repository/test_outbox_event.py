from unittest.mock import AsyncMock, MagicMock, call

import pytest

from src.models.outbox_event import OutboxEventModel
from src.models.workflow_run import WorkflowRunModel
from src.models.workflow_stage_execution import WorkflowStageExecutionModel
from src.repositories.outbox_event import OutboxEventRepository


@pytest.fixture
def db_handler():
    handler = MagicMock()
    handler.get_async_session = AsyncMock()
    return handler


@pytest.fixture
def repository(db_handler):
    return OutboxEventRepository(db_handler=db_handler)


@pytest.fixture
def mock_session(db_handler):
    session = MagicMock()

    transaction_context = MagicMock()
    transaction_context.__aenter__ = AsyncMock(return_value=None)
    transaction_context.__aexit__ = AsyncMock(return_value=False)

    session.begin.return_value = transaction_context
    session.flush = AsyncMock()

    session_context = MagicMock()
    session_context.__aenter__ = AsyncMock(return_value=session)
    session_context.__aexit__ = AsyncMock(return_value=False)

    db_handler.get_async_session.return_value = session_context

    return session


@pytest.mark.asyncio
async def test_create_workflow_dispatch_success(
    repository,
    mock_session,
):
    process_id = "process-123"
    stage = "requirement_analysis"

    initial_state = {
        "process_id": process_id,
        "process_type": "greenfield",
        "prompt": "Build an application",
        "input_ids": ["input-123"],
    }

    result = await repository.create_workflow_dispatch(
        process_id=process_id,
        stage=stage,
        initial_state=initial_state,
    )

    assert len(result) == 3

    workflow_run_id, stage_execution_id, outbox_event_id = result

    assert workflow_run_id
    assert stage_execution_id
    assert outbox_event_id

    mock_session.add_all.assert_called_once()

    created_objects = mock_session.add_all.call_args.args[0]

    assert len(created_objects) == 3

    workflow_run = created_objects[0]
    stage_execution = created_objects[1]
    outbox_event = created_objects[2]

    assert isinstance(workflow_run, WorkflowRunModel)
    assert isinstance(stage_execution, WorkflowStageExecutionModel)
    assert isinstance(outbox_event, OutboxEventModel)

    assert workflow_run.id == workflow_run_id
    assert workflow_run.process_id == process_id  # type: ignore
    assert workflow_run.status == "queued"  # type: ignore
    assert workflow_run.current_stage == stage  # type: ignore

    assert stage_execution.id == stage_execution_id
    assert stage_execution.workflow_run_id == workflow_run_id
    assert stage_execution.stage == stage  # type: ignore
    assert stage_execution.status == "queued"  # type: ignore
    assert stage_execution.attempt == 0  # type: ignore

    assert outbox_event.id == outbox_event_id
    assert outbox_event.event_type == "requirement_analysis"  # type: ignore
    assert outbox_event.aggregate_id == workflow_run_id
    assert outbox_event.status == "pending"  # type: ignore
    assert outbox_event.attempts == 0  # type: ignore

    assert outbox_event.payload == {
        "workflow_run_id": workflow_run_id,
        "stage_execution_id": stage_execution_id,
        "initial_state": initial_state,
        "generation": 0,
    }  # type: ignore

    mock_session.flush.assert_awaited_once()
    assert outbox_event.claim_token is None
    assert outbox_event.deduplication_key == (
        f"workflow-stage:{stage_execution_id}:generation:0"
    )  # type: ignore


@pytest.mark.asyncio
async def test_create_workflow_dispatch_flush_failure_rolls_back(
    repository,
    mock_session,
):
    mock_session.flush.side_effect = RuntimeError("Database insertion failed")

    with pytest.raises(RuntimeError, match="Database insertion failed"):
        await repository.create_workflow_dispatch(
            process_id="process-123",
            stage="requirement_analysis",
            initial_state={
                "process_id": "process-123",
                "prompt": "Build an application",
            },
        )

    mock_session.add_all.assert_called_once()
    mock_session.flush.assert_awaited_once()


@pytest.mark.asyncio
async def test_create_workflow_dispatch_uses_single_transaction(
    repository,
    mock_session,
):
    await repository.create_workflow_dispatch(
        process_id="process-123",
        stage="requirement_analysis",
        initial_state={
            "process_id": "process-123",
            "prompt": "Build an application",
        },
    )

    mock_session.begin.assert_called_once()
    mock_session.flush.assert_awaited_once()


@pytest.mark.asyncio
async def test_create_workflow_dispatch_preserves_initial_state(
    repository,
    mock_session,
):
    initial_state = {
        "process_id": "process-123",
        "process_type": "existing_repository",
        "prompt": "Improve the existing application",
        "input_ids": ["input-1", "input-2"],
        "input_documents": [
            {
                "filename": "requirements.pdf",
                "content": "Application requirements",
            }
        ],
    }

    await repository.create_workflow_dispatch(
        process_id="process-123",
        stage="requirement_analysis",
        initial_state=initial_state,
    )

    outbox_event = mock_session.add_all.call_args.args[0][2]

    assert outbox_event.payload["initial_state"] == initial_state
