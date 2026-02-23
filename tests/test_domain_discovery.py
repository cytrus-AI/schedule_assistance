import unittest
from datetime import datetime, timezone

from event_monitor.capabilities.search_adapter import SearchAdapter
from event_monitor.domain.domain_discovery import discover_official_domains
from event_monitor.models import CandidateSource, EventConfig


class _StubSearchAdapter(SearchAdapter):
    def __init__(self, items: list[CandidateSource]) -> None:
        self.items = items

    def search(self, event: EventConfig) -> list[CandidateSource]:
        return self.items


class DomainDiscoveryTests(unittest.TestCase):
    def test_pick_official_like_domains(self) -> None:
        now = datetime.now(timezone.utc)
        items = [
            CandidateSource(
                url="https://www.dataq.or.kr/www/accept/schedule.do",
                title="데이터자격시험 일정",
                snippet="빅데이터분석기사 원서접수 일정",
                score=0.9,
                published_at=now,
            ),
            CandidateSource(
                url="https://blog.naver.com/abc",
                title="빅분기 후기",
                snippet="개인 후기",
                score=0.8,
                published_at=now,
            ),
        ]
        event = EventConfig(
            event_id="evt-1",
            name="빅분기 접수 일정",
            query="빅데이터분석기사 원서접수",
            trusted_domains=[],
            seed_urls=[],
            timezone="Asia/Seoul",
            recency_days=30,
            max_results=5,
        )
        domains = discover_official_domains(event, _StubSearchAdapter(items), max_domains=3)
        self.assertIn("dataq.or.kr", domains)


if __name__ == "__main__":
    unittest.main()

