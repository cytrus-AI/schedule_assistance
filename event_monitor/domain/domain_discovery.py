from __future__ import annotations

import re
from dataclasses import replace
from urllib.parse import urlparse

from event_monitor.capabilities.search_adapter import SearchAdapter
from event_monitor.models import EventConfig

NOISY_DOMAINS = {
    "namu.wiki",
    "instagram.com",
    "t.me",
    "blog.naver.com",
    "tistory.com",
    "x.com",
    "twitter.com",
    "youtube.com",
}


def discover_official_domains(
    event: EventConfig,
    search_adapter: SearchAdapter,
    max_domains: int = 5,
) -> list[str]:
    # Use broad search first, then rank hosts as likely official domains.
    seed_event = replace(
        event,
        trusted_domains=[],
        max_results=max(event.max_results, 10),
        recency_days=max(event.recency_days, 365),
    )
    candidates = search_adapter.search(seed_event)
    if not candidates:
        return []

    keyword_tokens = _keywords(event)
    scores: dict[str, float] = {}
    for item in candidates:
        host = _host(item.url)
        if not host:
            continue
        score = 0.0
        text = f"{item.title} {item.snippet} {item.url}".lower()

        if host in NOISY_DOMAINS or any(host.endswith(f".{n}") for n in NOISY_DOMAINS):
            score -= 0.6

        if host.endswith(".go.kr") or host.endswith(".or.kr") or host.endswith(".ac.kr"):
            score += 0.5
        if host.endswith(".co.kr"):
            score += 0.2

        if "official" in text or "공식" in text:
            score += 0.2

        matched = sum(1 for token in keyword_tokens if token in text)
        if matched:
            score += min(0.6, matched * 0.08)

        if host not in scores or score > scores[host]:
            scores[host] = score

    ranked = sorted(scores.items(), key=lambda x: x[1], reverse=True)
    domains = [host for host, score in ranked if score >= 0.15]
    return domains[:max_domains]


def _host(url: str) -> str:
    host = urlparse(url).netloc.lower()
    if host.startswith("www."):
        host = host[4:]
    return host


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

