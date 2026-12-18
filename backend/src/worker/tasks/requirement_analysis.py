from typing import Any, cast

from sqlalchemy.exc import InterfaceError, OperationalError

from src.builder import get_services
from src.repositories.workflow_stage_execution import LeaseOwnershipError
from src.worker.celery_app import celery_app
from src.worker.runtime import run_async
from src.workflow.state import AgentifyState


def is_retryable_error(error: Exception) -> bool:
    """Identify transient infrastructure failures."""
    return isinstance(
        error,
        (
            TimeoutError,
            ConnectionError,
            OperationalError,
            InterfaceError,
        ),
    )


@celery_app.task(
    name="requirement_analysis",
    bind=True,
    max_retries=3,
)
def requirement_analysis(
    self,
    workflow_run_id: str,
    stage_execution_id: str,
    initial_state: dict[str, Any],
    expected_generation: int,
) -> dict[str, Any]:

    task_id = self.request.id

    if not task_id:
        raise RuntimeError("Celery task ID is required")

    workflow_execution_service = get_services().workflow_execution_service

    try:
        return run_async(
            workflow_execution_service.execute_requirement_analysis(
                workflow_run_id=workflow_run_id,
                stage_execution_id=stage_execution_id,
                task_id=task_id,
                initial_state=cast(AgentifyState, initial_state),
                expected_generation=expected_generation,
            )
        )

    except Exception as execution_error:
        if isinstance(execution_error, LeaseOwnershipError):
            raise
        execution_identity = getattr(
            execution_error,
            "workflow_execution_identity",
            None,
        )

        # Errors before lease acquisition have no execution identity.
        # Do not retry or modify workflow state in this case.
        if not isinstance(execution_identity, dict):
            raise

        retryable = is_retryable_error(execution_error)

        if retryable and self.request.retries < self.max_retries:
            try:
                run_async(
                    workflow_execution_service.release_requirement_analysis(
                        execution_identity=execution_identity,
                        initial_state=initial_state,
                        error=(
                            "Requirement analysis retry: "
                            f"{type(execution_error).__name__}"
                        ),
                    )
                )
            except LeaseOwnershipError:
                raise
            except Exception as release_error:
                execution_error.add_note(
                    "Could not release workflow lease for retry: "
                    f"{type(release_error).__name__}"
                )
                raise execution_error from release_error

        # Permanent failure or retry exhaustion.
        try:
            run_async(
                workflow_execution_service.fail_requirement_analysis(
                    execution_identity=execution_identity,
                    error=(
                        "Requirement analysis failed: "
                        f"{type(execution_error).__name__}"
                    ),
                )
            )

        except Exception as terminal_error:
            # Preserve the original execution error.
            execution_error.add_note(
                "Could not persist terminal workflow failure: "
                f"{type(terminal_error).__name__}"
            )

        raise
