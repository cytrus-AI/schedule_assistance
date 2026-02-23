import unittest
from datetime import datetime, timezone

from event_monitor.domain.source_review import format_quality_report, review_sources
from event_monitor.models import CandidateSource, EventConfig


class SourceReviewTests(unittest.TestCase):
    def test_review_scores_trusted_domain_higher(self) -> None:
        event = EventConfig(
            event_id="evt-1",
            name="빅분기 접수 일정",
            query="site:q-net.or.kr 빅데이터분석기사 원서접수",
            trusted_domains=["q-net.or.kr"],
            seed_urls=[],
            timezone="Asia/Seoul",
            recency_days=365,
            max_results=10,
        )
        now = datetime.now(timezone.utc)
        sources = [
            CandidateSource(
                url="https://www.q-net.or.kr/anc001.do?id=anc001011",
                title="Q-Net 공지사항 빅데이터분석기사 원서접수 안내",
                snippet="원서접수 기간 안내",
                score=0.9,
                published_at=now,
            ),
            CandidateSource(
                url="https://namu.wiki/w/빅데이터분석기사",
                title="빅데이터분석기사 - 나무위키",
                snippet="자격증 설명",
                score=0.9,
                published_at=now,
            ),
        ]
        reviewed = review_sources(event, sources)
        self.assertGreaterEqual(len(reviewed), 2)
        self.assertTrue(reviewed[0].url.endswith("anc001.do?id=anc001011"))
        self.assertGreater(reviewed[0].score, reviewed[1].score)

    def test_format_quality_report(self) -> None:
        event = EventConfig(
            event_id="evt-1",
            name="테스트 이벤트",
            query="테스트 일정",
            trusted_domains=[],
            seed_urls=[],
            timezone="Asia/Seoul",
            recency_days=30,
            max_results=5,
        )
        now = datetime.now(timezone.utc)
        reviewed = review_sources(
            event,
            [
                CandidateSource(
                    url="https://example.com/a",
                    title="테스트 일정 안내",
                    snippet="테스트",
                    score=0.9,
                    published_at=now,
                )
            ],
        )
        text = format_quality_report(event, reviewed)
        self.assertIn("Event Search Review", text)
        self.assertIn("Top sources", text)


if __name__ == "__main__":
    unittest.main()
