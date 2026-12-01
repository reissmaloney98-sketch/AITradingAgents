"""Audit log: every message on the bus is stored, so any trade can be replayed step by step."""
from datetime import datetime

from sqlalchemy import DateTime, Integer, String, Text, create_engine, func, select
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column

from .messages import Envelope


class Base(DeclarativeBase):
    pass


class AuditMessage(Base):
    __tablename__ = "audit_messages"

    row: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    msg_id: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    stream: Mapped[str] = mapped_column(String(100), index=True)
    type: Mapped[str] = mapped_column(String(100), index=True)
    source: Mapped[str] = mapped_column(String(100))
    trade_id: Mapped[str | None] = mapped_column(String(64), index=True, nullable=True)
    causation_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    ts: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    data: Mapped[str] = mapped_column(Text)


class AuditLog:
    def __init__(self, db_url: str):
        self.engine = create_engine(db_url)
        Base.metadata.create_all(self.engine)

    def record_many(self, items: list[tuple[str, Envelope]]) -> int:
        """Store (stream, envelope) pairs. Re-delivered duplicates are ignored. Returns rows added."""
        if not items:
            return 0
        with Session(self.engine) as s:
            ids = [e.id for _, e in items]
            have = set(s.scalars(select(AuditMessage.msg_id).where(AuditMessage.msg_id.in_(ids))))
            new = [AuditMessage(msg_id=e.id, stream=st, type=e.type, source=e.source, trade_id=e.trade_id,
                                causation_id=e.causation_id, ts=e.ts, data=e.to_json())
                   for st, e in items if e.id not in have]
            s.add_all(new)
            s.commit()
            return len(new)

    def count(self, stream: str | None = None) -> int:
        with Session(self.engine) as s:
            q = select(func.count()).select_from(AuditMessage)
            if stream:
                q = q.where(AuditMessage.stream == stream)
            return s.scalar(q) or 0

    def trace(self, trade_id: str) -> list[Envelope]:
        """Every message for one trade idea, in time order."""
        with Session(self.engine) as s:
            rows = s.scalars(select(AuditMessage).where(AuditMessage.trade_id == trade_id)
                             .order_by(AuditMessage.ts, AuditMessage.row))
            return [Envelope.from_json(r.data) for r in rows]
