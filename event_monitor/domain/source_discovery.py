from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone

from event_monitor.capabilities.search_adapter import SearchAdapter
from event_monitor.models import CandidateSource, EventConfig

STOPWORDS = {
    "official",
    "schedule",
    "event",
    "events",
    "start",
    "end",
    "open",
    "ticket",
    "tickets",
    "공식",
    "일정",
    "행사",
    "이벤트",
    "시작일",
    "종료일",
    "예매",
    "티케팅",
    "접수",
    "시험",
    "기사",
}


def discover_sources(event: EventConfig, search_adapter: SearchAdapter) -> list[CandidateSource]:
    now = datetime.now(timezone.utc)
    discovered = list(search_adapter.search(event))
    seeded = [
        CandidateSource(
            url=url,
            title=f"{event.name} (seed)",
            snippet="Seed URL",
            score=0.95,
            published_at=None,
        )
        for url in event.seed_urls
    ]
    merged: dict[str, CandidateSource] = {}
    for source in seeded + discovered:
        prev = merged.get(source.url)
        if prev is None or source.score > prev.score:
            merged[source.url] = source

    min_allowed = now - timedelta(days=max(0, event.recency_days))
    filtered = []
    for source in merged.values():
        if source.published_at and source.published_at < min_allowed:
            continue
        if not _is_relevant_source(event, source):
            continue
        filtered.append(source)

    filtered.sort(key=lambda item: item.score, reverse=True)
    return filtered[: max(1, event.max_results)]


def _is_relevant_source(event: EventConfig, source: CandidateSource) -> bool:
    keywords = _build_distinctive_keywords(event)
    if not keywords:
        return True
    haystack = f"{source.title} {source.snippet} {source.url}".lower()
    match_count = sum(1 for keyword in keywords if keyword in haystack)
    # If many keywords exist, require at least 2 matches to avoid broad false positives.
    required = 2 if len(keywords) >= 4 else 1
    return match_count >= required


def _build_distinctive_keywords(event: EventConfig) -> list[str]:
    merged = f"{event.name} {event.query}"
    raw_tokens = re.split(r"[\s,./:;|()[\]{}<>\"'`~!@#$%^&*+=?-]+", merged.lower())
    keywords = []
    for token in raw_tokens:
        token = token.strip()
        if len(token) < 2:
            continue
        if token.isdigit():
            continue
        if token in STOPWORDS:
            continue
        if token not in keywords:
            keywords.append(token)
    return keywords[:8]
