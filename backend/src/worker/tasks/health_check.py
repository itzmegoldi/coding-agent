from src.worker.celery_app import celery_app


@celery_app.task(
    name="health_check",
    bind=True,
    max_retries=3,
)
def health_check(self) -> dict[str, str]:
    return {
        "status": "healthy",
        "worker": self.request.hostname or "unknown",
    }
