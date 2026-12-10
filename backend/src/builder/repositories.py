from typing_extensions import Self

from src.pkg.db import IHandler
from src.repositories.process import ProcessRepository
from src.repositories.process_input import ProcessInputRepository
from src.repositories.requirement import RequirementRepository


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
