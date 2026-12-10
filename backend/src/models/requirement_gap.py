from sqlalchemy import CheckConstraint, Column, ForeignKey, Index, String, Text, JSON

from src.pkg.db import BaseModel


class RequirementGapModel(BaseModel):
    __tablename__ = "requirement_gaps"

    __table_args__ = (
        CheckConstraint(
            "gap_type IN ('ambiguity', 'missing_information', 'conflict')",
            name="ck_requirement_gaps_type",
        ),
        CheckConstraint(
            "severity IN ('low', 'medium', 'high', 'critical')",
            name="ck_requirement_gaps_severity",
        ),
        CheckConstraint(
            "status IN ('open', 'resolved', 'waived')",
            name="ck_requirement_gaps_status",
        ),
        Index("ix_requirement_gaps_process_id", "process_id"),
        Index("ix_requirement_gaps_requirement_id", "requirement_id"),
    )
    process_id = Column(
        String,
        ForeignKey("processes.id", ondelete="CASCADE"),
        nullable=False,
    )
    requirement_id = Column(
        String,
        ForeignKey("requirements.id", ondelete="CASCADE"),
        nullable=True,
    )
    gap_type = Column(String(50), nullable=False)
    description = Column(Text, nullable=False)

    impact = Column(Text, nullable=False)

    question = Column(Text, nullable=False)

    suggested_answers = Column(
        JSON,
        nullable=False,
        default=list,
        server_default="[]",
    )
    severity = Column(
        String(20),
        nullable=False,
        default="medium",
    )
    status = Column(
        String(20),
        nullable=False,
        default="open",
    )
    resolution = Column(Text, nullable=True)
