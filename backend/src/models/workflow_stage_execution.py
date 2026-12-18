from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    Column,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
)

from src.pkg.db import BaseModel


class WorkflowStageExecutionModel(BaseModel):
    __tablename__ = "workflow_stage_executions"

    __table_args__ = (
        CheckConstraint(
            "status IN ('pending', 'queued', 'running', 'paused', "
            "'completed', 'failed')",
            name="ck_workflow_stage_executions_status",
        ),
        CheckConstraint(
            "attempt >= 0",
            name="ck_workflow_stage_executions_attempt",
        ),
        UniqueConstraint(
            "workflow_run_id",
            "stage",
            name="uq_workflow_stage_executions_run_stage",
        ),
        Index(
            "ix_workflow_stage_executions_workflow_run_id",
            "workflow_run_id",
        ),
        Index(
            "ix_workflow_stage_executions_status",
            "status",
        ),
        Index(
            "ix_workflow_stage_executions_status_lease",
            "status",
            "lease_expires_at",
        ),
    )

    workflow_run_id = Column(
        String,
        ForeignKey("workflow_runs.id", ondelete="CASCADE"),
        nullable=False,
    )
    stage = Column(String(50), nullable=False)
    status = Column(String(30), nullable=False, default="pending")
    attempt = Column(Integer, nullable=False, default=0)
    task_id = Column(String(255), nullable=True)
    started_at = Column(BigInteger, nullable=True)
    completed_at = Column(BigInteger, nullable=True)
    error = Column(String, nullable=True)
    heartbeat_at = Column(
        BigInteger,
        nullable=True,
    )
    lease_expires_at = Column(
        BigInteger,
        nullable=True,
    )
    lease_token = Column(
        String(36),
        nullable=True,
    )
    generation = Column(
        Integer,
        nullable=False,
        default=0,
        server_default="0",
    )
