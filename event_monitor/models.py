from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime


@dataclass(frozen=True)
class EventConfig:
    event_id: str
    name: str
    query: str
    trusted_domains: list[str] = field(default_factory=list)
    seed_urls: list[str] = field(default_factory=list)
    timezone: str = "Asia/Seoul"
    recency_days: int = 30
    max_results: int = 5


@dataclass(frozen=True)
class CandidateSource:
    url: str
    title: str
    snippet: str
    score: float
    published_at: datetime | None = None


@dataclass(frozen=True)
class FetchedDocument:
    url: str
    status: str
    content_type: str
    text: str
    fetched_at: datetime
    error: str | None = None


@dataclass(frozen=True)
class DeliveryResult:
    status: str
    message_id: str
    sent_at: datetime
