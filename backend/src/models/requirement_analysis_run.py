from sqlalchemy import (
    Column,
    ForeignKey,
    Index,
    String,
    UniqueConstraint,
)

from src.pkg.db import BaseModel


class RequirementAnalysisRunModel(BaseModel):
    __tablename__ = "requirement_analysis_runs"

    __table_args__ = (
        UniqueConstraint(
            "process_id",
            "workflow_run_id",
            name="uq_requirement_analysis_runs_process_workflow",
        ),
        Index(
            "ix_requirement_analysis_runs_process_id",
            "process_id",
        ),
    )

    process_id = Column(
        String,
        ForeignKey("processes.id", ondelete="CASCADE"),
        nullable=False,
    )

    workflow_run_id = Column(String(255), nullable=False)

    result_hash = Column(String(64), nullable=False)
