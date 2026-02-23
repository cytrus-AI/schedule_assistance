import unittest

from event_monitor.domain.event_registry import merge_event_update, parse_event_from_text
from event_monitor.models import EventConfig


class EventRegistryTests(unittest.TestCase):
    def test_parse_event_from_text(self) -> None:
        text = (
            "이벤트: Seoul Mobility Week 2026, "
            "검색어: Seoul Mobility Week 2026 official schedule, "
            "공식사이트 https://seoulmobilityweek.kr, 최근 45일, 최대 결과 8"
        )
        event = parse_event_from_text(text, default_timezone="Asia/Seoul")

        self.assertEqual(event.name, "Seoul Mobility Week 2026")
        self.assertEqual(event.query, "Seoul Mobility Week 2026 official schedule")
        self.assertIn("seoulmobilityweek.kr", event.trusted_domains)
        self.assertIn("https://seoulmobilityweek.kr", event.seed_urls)
        self.assertEqual(event.recency_days, 45)
        self.assertEqual(event.max_results, 8)

    def test_merge_event_update(self) -> None:
        original = EventConfig(
            event_id="seoul-mobility-week-2026",
            name="Seoul Mobility Week 2026",
            query="Seoul Mobility Week 2026 official schedule",
            trusted_domains=["seoulmobilityweek.kr"],
            seed_urls=[],
            timezone="Asia/Seoul",
            recency_days=30,
            max_results=5,
        )
        updated = merge_event_update(
            original,
            "최근 60일, 최대 결과 10, 공식사이트 https://expo.seoul.kr",
            default_timezone="Asia/Seoul",
        )
        self.assertEqual(updated.name, original.name)
        self.assertEqual(updated.recency_days, 60)
        self.assertEqual(updated.max_results, 10)
        self.assertIn("expo.seoul.kr", updated.trusted_domains)
        self.assertIn("https://expo.seoul.kr", updated.seed_urls)


if __name__ == "__main__":
    unittest.main()
