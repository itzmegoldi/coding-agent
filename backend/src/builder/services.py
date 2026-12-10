from typing_extensions import Self
from langchain_core.language_models import BaseChatModel

from src.repositories.process import ProcessRepository
from src.services.process import ProcessService
from src.pkg.s3 import S3Client
from src.repositories.process_input import ProcessInputRepository
from src.services.process_input import ProcessInputService
from src.repositories.requirement import RequirementRepository
from src.services.requirement import RequirementService
from src.services.workflow import WorkflowService
from src.pkg.db import IHandler


class Services:

    def with_process_service(
        self,
        process_repository: ProcessRepository,
    ) -> Self:
        self.process_service = ProcessService(
            process_repository=process_repository,
        )
        return self

    def with_process_input_service(
        self,
        process_repository: ProcessRepository,
        process_input_repository: ProcessInputRepository,
        s3_client: S3Client,
    ) -> Self:

        self.process_input_service = ProcessInputService(
            process_repository=process_repository,
            process_input_repository=process_input_repository,
            s3_client=s3_client,
        )

        return self

    def with_requirement_service(
        self,
        process_repository: ProcessRepository,
        requirement_repository: RequirementRepository,
    ) -> Self:
        self.requirement_service = RequirementService(
            process_repository=process_repository,
            requirement_repository=requirement_repository,
        )
        return self

    def with_workflow_service(
        self,
        db_handler: IHandler,
        llm: BaseChatModel,
        requirement_service: RequirementService,
    ) -> Self:
        self.workflow_service = WorkflowService(
            db_handler=db_handler,
            llm=llm,
            requirement_service=requirement_service,
        )
        return self
