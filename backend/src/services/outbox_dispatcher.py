import asyncio
from typing import Any

from src.repositories.outbox_event import OutboxEventRepository
from src.worker.celery_app import celery_app
from src.pkg import logging

logger = logging.get_logger()


class OutboxDispatcherService:
    def __init__(
        self,
        outbox_event_repository: OutboxEventRepository,
    ) -> None:
        self.outbox_event_repository = outbox_event_repository

    async def dispatch_pending_events(
        self,
        batch_size: int = 10,
    ) -> dict[str, int]:
        events = await self.outbox_event_repository.claim_pending_events(
            batch_size=batch_size,
        )

        published = 0
        failed = 0

        for event in events:
            try:
                await self._publish_event(event)
            except Exception:
                logger.exception(
                    "Failed to publish outbox event",
                    extra={"outbox_event_id": event["id"]},
                )

                await self.outbox_event_repository.schedule_retry(
                    event_id=event["id"],
                    claim_token=event["claim_token"],
                    error="Celery dispatch failed",
                )
                failed += 1
                continue

            try:
                await self.outbox_event_repository.mark_published(
                    event_id=event["id"],
                    claim_token=event["claim_token"],
                )
                published += 1
            except Exception:
                logger.exception(
                    "Task published but outbox event could not be marked " "published",
                    extra={"outbox_event_id": event["id"]},
                )
                failed += 1

        return {
            "claimed": len(events),
            "published": published,
            "failed": failed,
        }

    @staticmethod
    async def _publish_event(event: dict[str, Any]) -> None:
        event_type = event["event_type"]
        payload = event["payload"]

        if event_type == "requirement_analysis":
            await asyncio.to_thread(
                celery_app.send_task,
                "requirement_analysis",
                kwargs={
                    "workflow_run_id": payload["workflow_run_id"],
                    "stage_execution_id": payload["stage_execution_id"],
                    "initial_state": payload["initial_state"],
                    "expected_generation": payload["generation"],
                },
                queue="requirement",
                task_id=event["id"],
            )
            return

        raise ValueError(f"Unsupported outbox event type: {event_type}")
