from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from src.services.outbox_dispatcher import OutboxDispatcherService


@pytest.fixture
def outbox_repository():
    repository = MagicMock()
    repository.claim_pending_events = AsyncMock()
    repository.mark_published = AsyncMock()
    repository.schedule_retry = AsyncMock()
    return repository


@pytest.fixture
def dispatcher(outbox_repository):
    return OutboxDispatcherService(
        outbox_event_repository=outbox_repository,
    )


@pytest.fixture
def requirement_event():
    return {
        "id": "outbox-event-1",
        "event_type": "requirement_analysis",
        "attempts": 1,
        "claim_token": "claim-1",
        "payload": {
            "workflow_run_id": "workflow-run-1",
            "stage_execution_id": "stage-execution-1",
            "initial_state": {
                "process_id": "process-1",
            },
            "generation": 0,
        },
    }


@pytest.mark.asyncio
async def test_dispatch_pending_events_success(
    dispatcher,
    outbox_repository,
    requirement_event,
):
    outbox_repository.claim_pending_events.return_value = [requirement_event]

    with patch("src.services.outbox_dispatcher.celery_app.send_task") as send_task:
        result = await dispatcher.dispatch_pending_events()

    send_task.assert_called_once_with(
        "requirement_analysis",
        kwargs={
            "workflow_run_id": "workflow-run-1",
            "stage_execution_id": "stage-execution-1",
            "initial_state": {
                "process_id": "process-1",
            },
            "expected_generation": 0,
        },
        queue="requirement",
        task_id="outbox-event-1",
    )

    outbox_repository.mark_published.assert_awaited_once_with(
        event_id="outbox-event-1",
        claim_token="claim-1",
    )

    outbox_repository.schedule_retry.assert_not_awaited()

    assert result == {
        "claimed": 1,
        "published": 1,
        "failed": 0,
    }


@pytest.mark.asyncio
async def test_dispatch_pending_events_publish_failure(
    dispatcher,
    outbox_repository,
    requirement_event,
):
    outbox_repository.claim_pending_events.return_value = [requirement_event]

    with patch(
        "src.services.outbox_dispatcher.celery_app.send_task",
        side_effect=RuntimeError("Broker unavailable"),
    ):
        result = await dispatcher.dispatch_pending_events()

    outbox_repository.mark_published.assert_not_awaited()

    outbox_repository.schedule_retry.assert_awaited_once_with(
        event_id="outbox-event-1",
        claim_token="claim-1",
        error="Celery dispatch failed",
    )

    assert result == {
        "claimed": 1,
        "published": 0,
        "failed": 1,
    }


@pytest.mark.asyncio
async def test_dispatch_pending_events_unsupported_event(
    dispatcher,
    outbox_repository,
):
    outbox_repository.claim_pending_events.return_value = [
        {
            "id": "outbox-event-2",
            "event_type": "unsupported_event",
            "attempts": 1,
            "payload": {},
            "claim_token": "claim-2",
        }
    ]

    result = await dispatcher.dispatch_pending_events()

    outbox_repository.mark_published.assert_not_awaited()

    outbox_repository.schedule_retry.assert_awaited_once_with(
        event_id="outbox-event-2",
        claim_token="claim-2",
        error="Celery dispatch failed",
    )

    assert result == {
        "claimed": 1,
        "published": 0,
        "failed": 1,
    }


@pytest.mark.asyncio
async def test_dispatch_pending_events_empty_batch(
    dispatcher,
    outbox_repository,
):
    outbox_repository.claim_pending_events.return_value = []

    with patch("src.services.outbox_dispatcher.celery_app.send_task") as send_task:
        result = await dispatcher.dispatch_pending_events()

    send_task.assert_not_called()
    outbox_repository.mark_published.assert_not_awaited()
    outbox_repository.schedule_retry.assert_not_awaited()

    assert result == {
        "claimed": 0,
        "published": 0,
        "failed": 0,
    }


@pytest.mark.asyncio
async def test_dispatch_pending_events_repository_claim_failure(
    dispatcher,
    outbox_repository,
):
    outbox_repository.claim_pending_events.side_effect = RuntimeError(
        "Database unavailable"
    )

    with pytest.raises(RuntimeError, match="Database unavailable"):
        await dispatcher.dispatch_pending_events()

    outbox_repository.mark_published.assert_not_awaited()
    outbox_repository.schedule_retry.assert_not_awaited()


@pytest.mark.asyncio
async def test_dispatch_pending_events_mark_published_failure(
    dispatcher,
    outbox_repository,
    requirement_event,
):
    outbox_repository.claim_pending_events.return_value = [requirement_event]
    outbox_repository.mark_published.side_effect = RuntimeError(
        "Database update failed"
    )

    with patch("src.services.outbox_dispatcher.celery_app.send_task"):
        result = await dispatcher.dispatch_pending_events()

    outbox_repository.mark_published.assert_awaited_once_with(
        event_id="outbox-event-1",
        claim_token="claim-1",
    )

    outbox_repository.schedule_retry.assert_not_awaited()

    assert result == {
        "claimed": 1,
        "published": 0,
        "failed": 1,
    }


@pytest.mark.asyncio
async def test_dispatch_pending_events_custom_batch_size(
    dispatcher,
    outbox_repository,
):
    outbox_repository.claim_pending_events.return_value = []

    await dispatcher.dispatch_pending_events(batch_size=25)

    outbox_repository.claim_pending_events.assert_awaited_once_with(batch_size=25)


@pytest.mark.asyncio
async def test_dispatch_passes_claim_token_to_repository(
    dispatcher,
    outbox_repository,
    requirement_event,
):
    outbox_repository.claim_pending_events.return_value = [
        requirement_event,
    ]

    with patch("src.services.outbox_dispatcher.celery_app.send_task"):
        await dispatcher.dispatch_pending_events()

    outbox_repository.mark_published.assert_awaited_once_with(
        event_id="outbox-event-1",
        claim_token="claim-1",
    )
