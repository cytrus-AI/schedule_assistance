from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime, timezone

from event_monitor.models import CandidateSource, EventConfig

NOISY_HOSTS = {
    "namu.wiki",
    "instagram.com",
    "t.me",
    "blog.naver.com",
    "tistory.com",
    "scribd.com",
}


@dataclass(frozen=True)
class ReviewedSource:
    url: str
    title: str
    snippet: str
    score: float
    reasons: list[str]
    observed_at: datetime


def review_sources(event: EventConfig, sources: list[CandidateSource]) -> list[ReviewedSource]:
    reviewed: list[ReviewedSource] = []
    keywords = _keywords(event)
    for source in sources:
        score = 0.0
        reasons: list[str] = []
        host = _host(source.url)
        haystack = f"{source.title} {source.snippet} {source.url}".lower()

        if any(host == d or host.endswith(f".{d}") for d in event.trusted_domains):
            score += 0.45
            reasons.append("trusted domain")

        matched = sum(1 for keyword in keywords if keyword in haystack)
        if matched:
            score += min(0.35, matched * 0.08)
            reasons.append(f"keyword match x{matched}")

        if source.published_at:
            days = (datetime.now(timezone.utc) - source.published_at).days
            if days <= max(7, event.recency_days):
                score += 0.1
                reasons.append("recent")

        if host in NOISY_HOSTS or any(host.endswith(f".{n}") for n in NOISY_HOSTS):
            score -= 0.25
            reasons.append("noisy source")

        if len(source.title.strip()) > 8:
            score += 0.05
            reasons.append("descriptive title")

        bounded = max(0.0, min(1.0, score))
        reviewed.append(
            ReviewedSource(
                url=source.url,
                title=source.title,
                snippet=source.snippet,
                score=bounded,
                reasons=reasons,
                observed_at=datetime.now(timezone.utc),
            )
        )

    reviewed.sort(key=lambda x: x.score, reverse=True)
    return reviewed


@dataclass(frozen=True)
class QualitySummary:
    best_source: str
    best_score: float
    date_hints: list[str]


def summarize_quality(reviewed: list[ReviewedSource], excerpts: dict[str, list[str]] | None = None) -> QualitySummary:
    if not reviewed:
        return QualitySummary(best_source="", best_score=0.0, date_hints=[])
    excerpt_map = excerpts or {}
    best = reviewed[0]
    for item in reviewed:
        if excerpt_map.get(item.url):
            best = item
            break
    hints = []
    if excerpt_map.get(best.url):
        hints = list(excerpt_map.get(best.url, []))
    else:
        for item in reviewed:
            texts = excerpt_map.get(item.url, [])
            if texts:
                hints.extend(texts)
    return QualitySummary(best_source=best.url, best_score=best.score, date_hints=hints[:5])


def format_quality_report(event: EventConfig, reviewed: list[ReviewedSource], top_n: int = 3) -> str:
    return format_quality_report_with_context(event, reviewed, top_n=top_n, domain_candidates=None, excerpts=None)


def format_quality_report_with_context(
    event: EventConfig,
    reviewed: list[ReviewedSource],
    top_n: int = 3,
    domain_candidates: list[str] | None = None,
    excerpts: dict[str, list[str]] | None = None,
) -> str:
    top = reviewed[:top_n]
    if not top:
        return (
            "Event Search Review\n"
            f"Event: {event.name}\n"
            f"Result: 신뢰 가능한 검색 결과를 찾지 못했습니다."
        )

    excerpt_map = excerpts or {}
    primary = top[0]
    if not excerpt_map.get(primary.url):
        for item in top:
            if excerpt_map.get(item.url):
                primary = item
                break
    primary_texts = excerpt_map.get(primary.url, [])
    lines = [
        "Event Search Review",
        f"Event: {event.name} ({event.event_id})",
        f"Reviewed: {len(reviewed)} sources",
        f"Domain candidates: {', '.join(domain_candidates) if domain_candidates else '-'}",
        f"Best source: {primary.url}",
        f"Best score: {primary.score:.2f}",
        "",
        "Date-like text found:",
    ]
    if primary_texts:
        for text in primary_texts[:3]:
            lines.append(f"- {text}")
    else:
        lines.append("- (none)")

    lines.extend(["", "Top sources:"])
    for idx, item in enumerate(top, 1):
        reason = ", ".join(item.reasons[:3]) if item.reasons else "n/a"
        lines.append(f"{idx}) {item.score:.2f} | {item.url}")
        lines.append(f"   title: {item.title[:100]}")
        lines.append(f"   why: {reason}")
        if excerpts:
            texts = excerpts.get(item.url, [])
            if texts:
                lines.append("   date-text:")
                for text in texts[:2]:
                    lines.append(f"   - {text}")
    return "\n".join(lines)


def _host(url: str) -> str:
    part = re.sub(r"^https?://", "", url.lower()).split("/", 1)[0]
    return part[4:] if part.startswith("www.") else part


def _keywords(event: EventConfig) -> list[str]:
    merged = f"{event.name} {event.query}".lower()
    tokens = re.split(r"[\s,./:;|()[\]{}<>\"'`~!@#$%^&*+=?-]+", merged)
    out: list[str] = []
    for token in tokens:
        token = token.strip()
        if len(token) < 2 or token.isdigit():
            continue
        if token not in out:
            out.append(token)
    return out[:10]
