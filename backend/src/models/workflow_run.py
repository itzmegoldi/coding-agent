from sqlalchemy import BigInteger, CheckConstraint, Column, ForeignKey, Index, String

from src.pkg.db import BaseModel


class WorkflowRunModel(BaseModel):
    __tablename__ = "workflow_runs"

    __table_args__ = (
        CheckConstraint(
            "status IN ('queued', 'running', 'paused', 'completed', 'failed')",
            name="ck_workflow_runs_status",
        ),
        Index(
            "ix_workflow_runs_process_id",
            "process_id",
        ),
        Index(
            "ix_workflow_runs_status",
            "status",
        ),
    )

    process_id = Column(
        String,
        ForeignKey("processes.id", ondelete="CASCADE"),
        nullable=False,
    )

    status = Column(
        String(30),
        nullable=False,
        default="queued",
    )

    current_stage = Column(
        String(50),
        nullable=True,
    )

    started_at = Column(
        BigInteger,
        nullable=True,
    )

    completed_at = Column(
        BigInteger,
        nullable=True,
    )

    error = Column(
        String,
        nullable=True,
    )
    heartbeat_at = Column(
        BigInteger,
        nullable=True,
    )

    lease_expires_at = Column(
        BigInteger,
        nullable=True,
    )
