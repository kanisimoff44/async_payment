from dataclasses import dataclass
from datetime import datetime
from uuid import UUID


@dataclass
class OutboxEvent:
    id: UUID
    aggregate_id: UUID
    event_type: str
    payload: dict
    published: bool
    created_at: datetime
    published_at: datetime | None
