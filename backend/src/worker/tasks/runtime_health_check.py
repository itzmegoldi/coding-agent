from sqlalchemy import text

from src.builder import get_clients
from src.worker.celery_app import celery_app
from src.worker.runtime import run_async


async def _check_dependencies() -> dict[str, bool]:
    clients = get_clients()

    redis_healthy = await clients.redis_client.ping()

    async with await clients.db_handler.get_async_session() as session:
        result = await session.execute(text("SELECT 1"))
        database_healthy = result.scalar_one() == 1

    if not redis_healthy:
        raise RuntimeError("Redis health check failed")

    if not database_healthy:
        raise RuntimeError("PostgreSQL health check failed")

    return {
        "redis": redis_healthy,
        "postgres": database_healthy,
    }


@celery_app.task(name="worker_runtime_health_check")
def worker_runtime_health_check() -> dict:
    dependencies = run_async(_check_dependencies())

    return {
        "status": "healthy",
        "dependencies": dependencies,
    }
