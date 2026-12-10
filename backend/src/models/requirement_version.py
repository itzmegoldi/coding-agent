from sqlalchemy import (
    Column,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
)

from src.pkg.db import BaseModel


class RequirementVersionModel(BaseModel):
    __tablename__ = "requirement_versions"

    __table_args__ = (
        UniqueConstraint(
            "requirement_id",
            "version",
            name="uq_requirement_versions_requirement_version",
        ),
        Index(
            "ix_requirement_versions_requirement_id",
            "requirement_id",
        ),
    )

    requirement_id = Column(
        String,
        ForeignKey("requirements.id", ondelete="CASCADE"),
        nullable=False,
    )

    version = Column(Integer, nullable=False)

    title = Column(String(255), nullable=False)

    description = Column(Text, nullable=False)

    acceptance_criteria = Column(
        JSON,
        nullable=False,
        default=list,
    )

    # References to the original ProcessInput records.
    # These are provenance references, not a knowledge graph.
    source_input_ids = Column(
        JSON,
        nullable=False,
        default=list,
    )

    change_summary = Column(Text, nullable=True)

    created_by = Column(String(255), nullable=True)
