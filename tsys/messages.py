"""The one message format every agent and service uses.

Every message is validated on the way in and on the way out. `trade_id` follows one trade idea end to end;
`causation_id` points at the message that caused this one. Together they make every decision traceable.
"""
import uuid
from datetime import datetime, timezone
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


def new_id(prefix: str = "msg") -> str:
    return f"{prefix}_{uuid.uuid4().hex}"


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Evidence(BaseModel):
    """A pointer to stored data that backs a claim (a bar, an indicator value, a news item)."""
    model_config = ConfigDict(extra="forbid")
    kind: str
    ref: dict[str, Any]


class Envelope(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    id: str = Field(default_factory=new_id)
    type: str = Field(min_length=1, max_length=100)
    schema_version: int = 1
    ts: datetime = Field(default_factory=utcnow)
    source: str = Field(min_length=1, max_length=100)
    trade_id: str | None = None
    causation_id: str | None = None
    reply_to: str | None = None
    payload: dict[str, Any] = Field(default_factory=dict)
    evidence: list[Evidence] = Field(default_factory=list)

    def to_json(self) -> str:
        return self.model_dump_json()

    @classmethod
    def from_json(cls, raw: str | bytes) -> "Envelope":
        return cls.model_validate_json(raw)

    def reply(self, *, type: str, source: str, payload: dict[str, Any] | None = None, **kw: Any) -> "Envelope":
        """A new message caused by this one: same trade_id, causation_id = this message."""
        return Envelope(type=type, source=source, trade_id=self.trade_id, causation_id=self.id,
                        payload=payload or {}, **kw)
