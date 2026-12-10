from sqlalchemy import (
    CheckConstraint,
    Column,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)

from src.pkg.db import BaseModel


class RequirementModel(BaseModel):
    __tablename__ = "requirements"

    __table_args__ = (
        CheckConstraint(
            "status IN ('draft', 'needs_clarification', 'confirmed', "
            "'approved', 'rejected', 'deferred')",
            name="ck_requirements_status",
        ),
        CheckConstraint(
            "requirement_type IN ('functional', 'non_functional', "
            "'business_rule', 'constraint')",
            name="ck_requirements_type",
        ),
        UniqueConstraint(
            "process_id",
            "requirement_key",
            name="uq_requirements_process_key",
        ),
        Index("ix_requirements_process_id", "process_id"),
        Index("ix_requirements_status", "status"),
    )

    process_id = Column(
        String,
        ForeignKey("processes.id", ondelete="CASCADE"),
        nullable=False,
    )

    requirement_key = Column(String(50), nullable=False)

    title = Column(String(255), nullable=False)

    description = Column(Text, nullable=False)

    requirement_type = Column(String(50), nullable=False)

    priority = Column(
        String(20),
        nullable=False,
        default="medium",
    )

    status = Column(
        String(50),
        nullable=False,
        default="draft",
    )

    current_version = Column(
        Integer,
        nullable=False,
        default=1,
    )
    title = None
