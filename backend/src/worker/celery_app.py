from celery import Celery
from kombu import Exchange, Queue

from src.builder.helper import fetch_pydantic_config
from src.worker.runtime import register_worker_lifecycle

register_worker_lifecycle()

config = fetch_pydantic_config()
redis_url = config.redis.url

default_exchange = Exchange("agentify", type="direct")

celery_app = Celery(
    "agentify",
    broker=redis_url,
    backend=redis_url,
)

celery_app.conf.update(
    task_serializer=config.celery.task_serializer,
    result_serializer=config.celery.result_serializer,
    accept_content=config.celery.accept_content,
    task_track_started=config.celery.task_track_started,
    task_acks_late=config.celery.task_acks_late,
    worker_prefetch_multiplier=config.celery.worker_prefetch_multiplier,
    task_reject_on_worker_lost=True,
    broker_connection_retry_on_startup=True,
    result_expires=3600,
    timezone="UTC",
    enable_utc=True,
    task_default_queue="default",
    task_default_exchange="agentify",
    task_default_exchange_type="direct",
    task_default_routing_key="default",
    task_queues=(
        Queue("default", default_exchange, routing_key="default"),
        Queue("requirement", default_exchange, routing_key="requirement"),
        Queue("planning", default_exchange, routing_key="planning"),
        Queue("build", default_exchange, routing_key="build"),
    ),
    task_routes={
        "health_check": {
            "queue": "default",
        },
        "worker_runtime_health_check": {
            "queue": "default",
        },
        "requirement_analysis": {
            "queue": "requirement",
        },
    },
)
celery_app.autodiscover_tasks(
    packages=["src.worker"],
)
