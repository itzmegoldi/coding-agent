from typing import Any

from src.builder import get_services
from src.worker.celery_app import celery_app
from src.worker.runtime import run_async


@celery_app.task(
    name="requirement_analysis",
    bind=True,
    max_retries=3,
)
def requirement_analysis(
    self,
    workflow_run_id: str,
    initial_state: dict[str, Any],
) -> dict[str, Any]:

    workflow_service = get_services().workflow_service

    return run_async(
        workflow_service.execute_requirement_analysis(
            workflow_run_id=workflow_run_id,
            initial_state=initial_state,  # type: ignore
        )
    )
