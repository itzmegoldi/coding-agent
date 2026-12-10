import asyncio
import logging
from collections.abc import Coroutine
from typing import Any

from celery.signals import worker_process_init, worker_process_shutdown

from src.builder import get_clients
from src.builder.helper import fetch_config_and_build_services

logger = logging.getLogger(__name__)

_event_loop: asyncio.AbstractEventLoop | None = None
_initialized = False


def initialize_worker_runtime(**kwargs: Any) -> None:
    """Initialize dependencies inside a prefork worker child."""
    global _event_loop, _initialized

    if _initialized:
        return

    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    _event_loop = loop

    try:
        fetch_config_and_build_services()
        _initialized = True
        logger.info("Agentify worker runtime initialized")
    except Exception:
        logger.exception("Failed to initialize Agentify worker runtime")
        _event_loop = None
        loop.close()
        asyncio.set_event_loop(None)
        raise


def run_async(coro: Coroutine[Any, Any, Any]) -> Any:
    """Execute an async operation on the worker's persistent event loop."""
    if not _initialized or _event_loop is None:
        coro.close()
        raise RuntimeError("Agentify worker runtime is not initialized")

    if _event_loop.is_running():
        coro.close()
        raise RuntimeError("Worker event loop is already running")

    return _event_loop.run_until_complete(coro)


def shutdown_worker_runtime(**kwargs: Any) -> None:
    """Close worker resources and its persistent event loop."""
    global _event_loop, _initialized

    loop = _event_loop

    if loop is None:
        return

    cleanup_error: Exception | None = None

    try:
        clients = get_clients()

        try:
            loop.run_until_complete(clients.redis_client.close())
        except Exception as exc:
            logger.exception("Failed to close Redis client")
            cleanup_error = exc

        try:
            loop.run_until_complete(clients.db_handler.close())
        except Exception as exc:
            logger.exception("Failed to close database resources")
            if cleanup_error is None:
                cleanup_error = exc

    finally:
        _initialized = False
        _event_loop = None
        asyncio.set_event_loop(None)
        loop.close()

        logger.info("Agentify worker runtime shut down")

    if cleanup_error is not None:
        raise cleanup_error


def register_worker_lifecycle() -> None:
    """Register lifecycle callbacks for Celery prefork workers."""
    worker_process_init.connect(
        initialize_worker_runtime,
        weak=False,
    )
    worker_process_shutdown.connect(
        shutdown_worker_runtime,
        weak=False,
    )
