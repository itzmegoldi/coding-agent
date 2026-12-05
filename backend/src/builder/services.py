from typing_extensions import Self

from src.repositories.process import ProcessRepository
from src.services.process import ProcessService
from src.pkg.s3 import S3Client
from src.repositories.process_input import ProcessInputRepository
from src.repositories.process import ProcessRepository
from src.services.process_input import ProcessInputService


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
