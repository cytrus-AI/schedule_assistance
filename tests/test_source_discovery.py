import unittest
from datetime import datetime, timezone

from event_monitor.capabilities.search_adapter import SearchAdapter
from event_monitor.domain.source_discovery import discover_sources
from event_monitor.models import CandidateSource, EventConfig


class _StubSearchAdapter(SearchAdapter):
    def __init__(self, sources: list[CandidateSource]) -> None:
        self.sources = sources

    def search(self, event: EventConfig) -> list[CandidateSource]:
        return self.sources


class SourceDiscoveryTests(unittest.TestCase):
    def test_filter_irrelevant_sources(self) -> None:
        event = EventConfig(
            event_id="evt-1",
            name="빅분기 기사 시험 접수",
            query="빅분기 기사 시험 접수 시작일 종료일 공식 일정",
            trusted_domains=[],
            seed_urls=[],
            timezone="Asia/Seoul",
            recency_days=30,
            max_results=5,
        )
        sources = [
            CandidateSource(
                url="https://example.com/relevant",
                title="빅분기 시험 일정 접수 안내",
                snippet="빅분기 원서접수 공지",
                score=0.9,
                published_at=datetime.now(timezone.utc),
            ),
            CandidateSource(
                url="https://example.com/irrelevant",
                title="전북대학교 학사 일정 공지",
                snippet="수강신청 일정 안내",
                score=0.95,
                published_at=datetime.now(timezone.utc),
            ),
        ]
        discovered = discover_sources(event, _StubSearchAdapter(sources))
        self.assertEqual(len(discovered), 1)
        self.assertEqual(discovered[0].url, "https://example.com/relevant")


if __name__ == "__main__":
    unittest.main()

