from __future__ import annotations

import json
import logging
from abc import ABC, abstractmethod
from datetime import datetime, timedelta, timezone
from typing import Optional
from urllib.parse import urlencode, urlparse
from urllib.request import Request, urlopen

from event_monitor.models import CandidateSource, EventConfig

logger = logging.getLogger(__name__)


class SearchAdapter(ABC):
    @abstractmethod
    def search(self, event: EventConfig) -> list[CandidateSource]:
        raise NotImplementedError


class NoopSearchAdapter(SearchAdapter):
    def search(self, event: EventConfig) -> list[CandidateSource]:
        logger.warning("Search provider is disabled. event_id=%s", event.event_id)
        return []


class SerpApiSearchAdapter(SearchAdapter):
    def __init__(self, api_key: str, timeout_seconds: int = 12) -> None:
        self.api_key = api_key
        self.timeout_seconds = timeout_seconds

    def search(self, event: EventConfig) -> list[CandidateSource]:
        if not self.api_key:
            logger.warning("SERPAPI_API_KEY is empty. event_id=%s", event.event_id)
            return []

        query = self._build_query(event)
        params = {
            "engine": "google",
            "q": query,
            "num": str(max(1, event.max_results)),
            "api_key": self.api_key,
            "hl": "ko",
        }
        if event.recency_days > 0:
            params["tbs"] = f"qdr:d{event.recency_days}"

        url = f"https://serpapi.com/search.json?{urlencode(params)}"
        request = Request(url=url, headers={"Accept": "application/json"})
        try:
            with urlopen(request, timeout=self.timeout_seconds) as response:
                payload = json.loads(response.read().decode("utf-8"))
        except Exception as exc:
            logger.exception("SerpAPI request failed. event_id=%s err=%s", event.event_id, exc)
            return []

        results = []
        organic = payload.get("organic_results", [])
        for idx, item in enumerate(organic):
            target_url = item.get("link", "")
            if not target_url:
                continue
            if event.trusted_domains and not _url_matches_domains(target_url, event.trusted_domains):
                continue
            score = max(0.3, 1.0 - (0.08 * idx))
            results.append(
                CandidateSource(
                    url=target_url,
                    title=item.get("title", ""),
                    snippet=item.get("snippet", ""),
                    score=score,
                    published_at=_parse_recency(item.get("date")),
                )
            )
        return results

    @staticmethod
    def _build_query(event: EventConfig) -> str:
        if not event.trusted_domains:
            return event.query
        domain_clause = " OR ".join(f"site:{domain}" for domain in event.trusted_domains)
        return f"{event.query} ({domain_clause})"


def _url_matches_domains(url: str, domains: list[str]) -> bool:
    host = urlparse(url).netloc.lower()
    for domain in domains:
        domain = domain.lower()
        if host == domain or host.endswith(f".{domain}"):
            return True
    return False


def _parse_recency(raw: Optional[str]) -> Optional[datetime]:
    if not raw:
        return None
    text = raw.strip().lower()
    now = datetime.now(timezone.utc)
    if text.endswith("days ago"):
        n = int(text.split()[0])
        return now - timedelta(days=n)
    if text.endswith("day ago"):
        return now - timedelta(days=1)
    return None

