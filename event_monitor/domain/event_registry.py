from __future__ import annotations

import hashlib
import re
from dataclasses import replace
from urllib.parse import urlparse

from event_monitor.models import EventConfig

URL_RE = re.compile(r"https?://[^\s)\]}>,\"']+", flags=re.IGNORECASE)
DOMAIN_RE = re.compile(r"\b(?:[a-zA-Z0-9-]+\.)+[a-zA-Z]{2,}\b")
MAX_RESULTS_RE = re.compile(r"(?:최대\s*결과|max\s*results?)\s*[:=]?\s*(\d+)", flags=re.IGNORECASE)
RECENCY_RE = re.compile(r"(?:최근|recency)\s*(\d+)\s*(?:일|days?)", flags=re.IGNORECASE)
QUERY_RE = re.compile(r"(?:검색어|query)\s*[:=]\s*([^\n;]+)", flags=re.IGNORECASE)
TZ_RE = re.compile(r"(?:timezone|타임존)\s*[:=]\s*([A-Za-z_]+/[A-Za-z_]+)", flags=re.IGNORECASE)


def parse_event_from_text(text: str, default_timezone: str) -> EventConfig:
    raw = " ".join(text.strip().split())
    name = _extract_name(raw)
    event_id = _slugify(name)
    query = _extract_query(raw, name)
    urls = _extract_urls(raw)
    domains = _extract_domains(raw)
    timezone_name = _extract_timezone(raw) or default_timezone
    recency_days = _extract_int(RECENCY_RE, raw, default=30, min_value=1, max_value=365)
    max_results = _extract_int(MAX_RESULTS_RE, raw, default=5, min_value=1, max_value=20)

    return EventConfig(
        event_id=event_id,
        name=name,
        query=query,
        trusted_domains=domains,
        seed_urls=urls,
        timezone=timezone_name,
        recency_days=recency_days,
        max_results=max_results,
    )


def merge_event_update(original: EventConfig, text: str, default_timezone: str) -> EventConfig:
    parsed = parse_event_from_text(text, default_timezone=default_timezone)

    # Name/query are optional in update text: preserve original unless explicit hints exist.
    name = parsed.name if _has_name_hint(text) else original.name
    query = parsed.query if QUERY_RE.search(text) else original.query
    trusted_domains = parsed.trusted_domains if parsed.trusted_domains else original.trusted_domains
    seed_urls = parsed.seed_urls if parsed.seed_urls else original.seed_urls
    timezone_name = parsed.timezone if TZ_RE.search(text) else original.timezone
    recency_days = parsed.recency_days if RECENCY_RE.search(text) else original.recency_days
    max_results = parsed.max_results if MAX_RESULTS_RE.search(text) else original.max_results

    return replace(
        original,
        name=name,
        query=query,
        trusted_domains=trusted_domains,
        seed_urls=seed_urls,
        timezone=timezone_name,
        recency_days=recency_days,
        max_results=max_results,
    )


def format_event_brief(event: EventConfig) -> str:
    domains = ", ".join(event.trusted_domains) if event.trusted_domains else "-"
    return (
        f"{event.event_id} | {event.name} | query={event.query} | "
        f"domains={domains} | tz={event.timezone} | recency={event.recency_days}d | max={event.max_results}"
    )


def _extract_name(text: str) -> str:
    quote_match = re.search(r"[\"“'‘](.+?)[\"”'’]", text)
    if quote_match:
        return quote_match.group(1).strip()

    named = re.search(r"(?:이벤트|행사|event)\s*[:=]?\s*([^\n,;]+)", text, flags=re.IGNORECASE)
    if named:
        candidate = named.group(1).strip()
        if candidate:
            return candidate

    chunks = re.split(r"[,.;/]", text)
    candidate = chunks[0].strip()
    if candidate:
        return candidate[:60]

    return "unnamed-event"


def _extract_query(text: str, default_name: str) -> str:
    match = QUERY_RE.search(text)
    if match:
        value = match.group(1).strip()
        # Stop query capture before known option markers often provided in one sentence.
        splitters = [
            ", 공식사이트",
            ", trusted",
            ", 최근",
            ", recency",
            ", 최대 결과",
            ", max results",
            ", timezone",
            ", 타임존",
        ]
        lowered = value.lower()
        cut = len(value)
        for splitter in splitters:
            pos = lowered.find(splitter.lower())
            if pos != -1:
                cut = min(cut, pos)
        return value[:cut].strip().rstrip(",")
    return f"{default_name} 시작일 종료일 공식 일정"


def _extract_domains(text: str) -> list[str]:
    domains = set()

    for url in URL_RE.findall(text):
        host = urlparse(url).netloc.lower()
        if host.startswith("www."):
            host = host[4:]
        if host:
            domains.add(host)

    # Only include bare domains that look explicit enough (contain a dot and no whitespace).
    for match in DOMAIN_RE.finditer(text):
        domain = match.group(0)
        # Skip file-like tokens in URL paths such as "/anc001.do".
        if match.start() > 0 and text[match.start() - 1] == "/":
            continue
        lowered = domain.lower()
        if lowered.startswith("www."):
            lowered = lowered[4:]
        # Skip common non-domain artifacts.
        if lowered.endswith((".json", ".py", ".md")):
            continue
        domains.add(lowered)

    return sorted(domains)


def _extract_urls(text: str) -> list[str]:
    seen = set()
    urls = []
    for url in URL_RE.findall(text):
        normalized = url.strip().rstrip(".,);")
        if normalized not in seen:
            seen.add(normalized)
            urls.append(normalized)
    return urls


def _extract_timezone(text: str) -> str | None:
    match = TZ_RE.search(text)
    if match:
        return match.group(1).strip()
    return None


def _extract_int(pattern: re.Pattern[str], text: str, default: int, min_value: int, max_value: int) -> int:
    match = pattern.search(text)
    if not match:
        return default
    value = int(match.group(1))
    if value < min_value:
        return min_value
    if value > max_value:
        return max_value
    return value


def _has_name_hint(text: str) -> bool:
    return bool(re.search(r"(?:이벤트|행사|event)\s*[:=]", text, flags=re.IGNORECASE) or re.search(r"[\"“'‘].+?[\"”'’]", text))


def _slugify(name: str) -> str:
    ascii_only = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    if ascii_only:
        return ascii_only[:48]
    digest = hashlib.sha1(name.encode("utf-8")).hexdigest()[:10]
    return f"event-{digest}"
