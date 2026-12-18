from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    Column,
    Index,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
)

from src.pkg.db import BaseModel


class OutboxEventModel(BaseModel):
    __tablename__ = "outbox_events"

    __table_args__ = (
        CheckConstraint(
            "status IN ('pending', 'processing', 'published', 'failed')",
            name="ck_outbox_events_status",
        ),
        CheckConstraint(
            "attempts >= 0",
            name="ck_outbox_events_attempts",
        ),
        UniqueConstraint(
            "deduplication_key",
            name="uq_outbox_events_deduplication_key",
        ),
        Index(
            "ix_outbox_events_status_created_at",
            "status",
            "created_at",
        ),
    )

    event_type = Column(String(100), nullable=False)
    aggregate_id = Column(String, nullable=False)
    payload = Column(JSON, nullable=False)

    status = Column(
        String(30),
        nullable=False,
        default="pending",
    )

    attempts = Column(Integer, nullable=False, default=0)
    available_at = Column(Integer, nullable=False)
    published_at = Column(BigInteger, nullable=True)
    error = Column(Text, nullable=True)
    locked_until = Column(BigInteger, nullable=True)

    claim_token = Column(String(36), nullable=True)
    deduplication_key = Column(String(255), nullable=True)
