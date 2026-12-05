
from sqlalchemy import CheckConstraint, Column, String

from src.pkg.db import BaseModel


class ProcessModel(BaseModel):
    __tablename__ = "processes"

    __table_args__ = (
        CheckConstraint(
            "process_type IN ('greenfield', 'existing_repository')",
            name="ck_processes_process_type",
        ),
        CheckConstraint(
            "status IN ('draft', 'analyzing', 'clarification_required', "
            "'ready_for_discovery', 'discovering', 'planning', "
            "'building', 'completed', 'failed')",
            name="ck_processes_status",
        ),
    )

    name = Column(String(255), nullable=False)
    description = Column(String, nullable=True)
    process_type = Column(String(50), nullable=False)
    status = Column(
        String(50),
        nullable=False,
        default="draft",
    )
