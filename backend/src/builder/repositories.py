from typing_extensions import Self

from src.pkg.db import IHandler
from src.repositories.process import ProcessRepository
from src.repositories.process_input import ProcessInputRepository
from src.repositories.requirement import RequirementRepository
from src.repositories.workflow_run import WorkflowRunRepository
from src.repositories.workflow_stage_execution import (
    WorkflowStageExecutionRepository,
)
from src.repositories.outbox_event import OutboxEventRepository


class Repositories:

    def with_process_repository(
        self,
        db_handler: IHandler,
    ) -> Self:
        self.process_repository = ProcessRepository(
            db_handler=db_handler,
        )
        return self

    def with_process_input_repository(
        self,
        db_handler: IHandler,
    ) -> Self:
        self.process_input_repository = ProcessInputRepository(db_handler=db_handler)
        return self

    def with_requirement_repository(self, db_handler: IHandler) -> Self:
        self.requirement_repository = RequirementRepository(db_handler=db_handler)
        return self

    def with_workflow_run_repository(self, db_handler: IHandler) -> Self:
        self.workflow_run_repository = WorkflowRunRepository(
            db_handler=db_handler,
        )
        return self

    def with_workflow_stage_execution_repository(
        self,
        db_handler: IHandler,
    ) -> Self:
        self.workflow_stage_execution_repository = WorkflowStageExecutionRepository(
            db_handler=db_handler
        )
        return self

    def with_outbox_event_repository(
        self,
        db_handler: IHandler,
    ) -> Self:
        self.outbox_event_repository = OutboxEventRepository(
            db_handler=db_handler,
        )
        return self
