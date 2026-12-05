from sqlalchemy import (
    CheckConstraint,
    Column,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
)

from src.pkg.db import BaseModel


class ProcessInputModel(BaseModel):
    __tablename__ = "process_inputs"

    __table_args__ = (
        CheckConstraint(
            "input_type IN ('prompt', 'document')",
            name="ck_process_inputs_input_type",
        ),
        CheckConstraint(
            "status IN ('pending', 'ready', 'failed')",
            name="ck_process_inputs_status",
        ),
        Index("ix_process_inputs_process_id", "process_id"),
    )

    process_id = Column(
        String,
        ForeignKey("processes.id", ondelete="CASCADE"),
        nullable=False,
    )

    input_type = Column(String(50), nullable=False)

    # Used for prompt inputs. Document content stays in S3.
    content = Column(Text, nullable=True)

    # Original uploaded filename, not used as the S3 object key.
    filename = Column(String(255), nullable=True)

    content_type = Column(String(150), nullable=True)

    file_size = Column(Integer, nullable=True)

    # S3 object key, not a public URL.
    storage_key = Column(String(1024), nullable=True)

    checksum = Column(String(64), nullable=True)

    status = Column(String(50), nullable=False, default="pending")
    deleted_at = None
