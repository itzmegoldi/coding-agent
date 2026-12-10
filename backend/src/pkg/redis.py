import json
from typing import Any

from redis.asyncio import Redis

from src.config.config import RedisConfig


class RedisClient:
    def __init__(self, config: RedisConfig) -> None:
        self.client: Redis = Redis.from_url(
            config.url,
            decode_responses=True,
            health_check_interval=30,
        )

    async def ping(self) -> bool:
        return bool(await self.client.ping())

    async def publish_event(
        self,
        process_id: str,
        event: dict[str, Any],
    ) -> str:
        stream_key = self._get_stream_key(process_id)

        event_id = await self.client.xadd(
            stream_key,
            {
                "event": str(event.get("event", "progress")),
                "payload": json.dumps(event),
            },
        )
        return event_id

    async def read_events(
        self,
        process_id: str,
        last_event_id: str = "0-0",
        block: int = 15000,
        count: int = 100,
    ) -> list[dict[str, Any]]:
        stream_key = self._get_stream_key(process_id)

        records = await self.client.xread(
            {stream_key: last_event_id},
            block=block,
            count=count,
        )

        events: list[dict[str, Any]] = []

        for _, messages in records:
            for event_id, fields in messages:
                events.append(
                    {
                        "id": event_id,
                        "event": fields["event"],
                        "payload": json.loads(fields["payload"]),
                    }
                )

        return events

    async def close(self) -> None:
        await self.client.aclose()

    @staticmethod
    def _get_stream_key(process_id: str) -> str:
        return f"agentify:process:{process_id}:progress"
