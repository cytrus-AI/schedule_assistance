from __future__ import annotations

import logging
import time
from typing import Callable

logger = logging.getLogger(__name__)


class IntervalScheduler:
    def __init__(self, interval_minutes: int) -> None:
        self.interval_seconds = max(60, interval_minutes * 60)

    def run_forever(self, fn: Callable[[], None]) -> None:
        while True:
            started = time.time()
            fn()
            elapsed = time.time() - started
            sleep_s = max(1, self.interval_seconds - int(elapsed))
            logger.info("Scheduler sleep %ss", sleep_s)
            time.sleep(sleep_s)

