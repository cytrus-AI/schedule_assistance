import unittest

from event_monitor.domain.date_text import extract_date_text_fragments


class DateTextTests(unittest.TestCase):
    def test_extract_fragments_with_schedule_hints(self) -> None:
        text = """
        2026년도 일정
        빅데이터 분석기사 제12회 필기 3.3~9 3.20 4.4(토)
        실기 5.18~22 6.5 6.20(토)
        """
        out = extract_date_text_fragments(text, max_items=3)
        self.assertGreaterEqual(len(out), 1)
        self.assertIn("3.3~9", out[0])


if __name__ == "__main__":
    unittest.main()

