from __future__ import annotations

import logging
from hashlib import sha256
from dataclasses import replace
from dataclasses import dataclass
from datetime import datetime, timezone

from event_monitor.capabilities.fetch_adapter import FetchAdapter
from event_monitor.capabilities.notify_adapter import NotifyAdapter
from event_monitor.capabilities.search_adapter import SearchAdapter
from event_monitor.capabilities.storage_adapter import StorageAdapter
from event_monitor.domain.date_text import extract_date_text_fragments
from event_monitor.domain.domain_discovery import discover_official_domains
from event_monitor.domain.source_discovery import discover_sources
from event_monitor.domain.source_review import format_quality_report_with_context, review_sources, summarize_quality
from event_monitor.models import EventConfig

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class RunSummary:
    events_total: int
    events_resolved: int
    changes_detected: int
    notifications_sent: int


class EventScheduleOrchestrator:
    def __init__(
        self,
        *,
        events: list[EventConfig],
        min_confidence: float,
        notify_channel: str,
        search_adapter: SearchAdapter,
        fetch_adapter: FetchAdapter,
        storage_adapter: StorageAdapter,
        notify_adapter: NotifyAdapter,
    ) -> None:
        self.events = events
        self.min_confidence = min_confidence
        self.notify_channel = notify_channel
        self.search_adapter = search_adapter
        self.fetch_adapter = fetch_adapter
        self.storage_adapter = storage_adapter
        self.notify_adapter = notify_adapter

    def run_once(self, dry_run: bool = False) -> RunSummary:
        events_resolved = 0
        changes_detected = 0
        notifications_sent = 0

        for event in self.events:
            logger.info("Processing event_id=%s name=%s", event.event_id, event.name)
            domain_candidates = list(event.trusted_domains)
            if not domain_candidates:
                domain_candidates = discover_official_domains(event, self.search_adapter)

            working_event = replace(event, trusted_domains=domain_candidates)
            sources = discover_sources(working_event, self.search_adapter)
            if not sources:
                logger.warning("No sources discovered. event_id=%s", event.event_id)
                continue

            reviewed = review_sources(event, sources)
            good = [item for item in reviewed if item.score >= self.min_confidence]
            if not good:
                logger.warning("No high-quality sources extracted. event_id=%s", event.event_id)
                continue

            excerpts: dict[str, list[str]] = {}
            for item in good[:3]:
                fetched = self.fetch_adapter.fetch(item.url)
                if fetched.status != "ok" or not fetched.text.strip():
                    continue
                fragments = extract_date_text_fragments(fetched.text, max_items=3)
                if fragments:
                    excerpts[item.url] = fragments

            events_resolved += 1
            report = format_quality_report_with_context(
                event,
                good,
                top_n=3,
                domain_candidates=domain_candidates,
                excerpts=excerpts,
            )
            summary = summarize_quality(good, excerpts=excerpts)
            self.storage_adapter.save_quality_report(
                event_id=event.event_id,
                report_text=report,
                top_sources=[item.url for item in good[:3]],
                domain_candidates=domain_candidates,
                best_source=summary.best_source,
                best_score=summary.best_score,
                date_hints=summary.date_hints,
                updated_at=datetime.now(timezone.utc).isoformat(),
            )
            dedupe_key = _make_quality_dedupe_key(event.event_id, good)
            changes_detected += 1
            if self.storage_adapter.has_notification(event.event_id, dedupe_key):
                logger.info("Duplicate notification skipped. event_id=%s", event.event_id)
                continue

            if dry_run:
                logger.info("Dry-run quality report event_id=%s\n%s", event.event_id, report)
                continue

            delivery = self.notify_adapter.send(self.notify_channel, report, dedupe_key)
            self.storage_adapter.save_notification(event.event_id, dedupe_key, delivery.status, delivery.message_id)
            notifications_sent += 1

        return RunSummary(
            events_total=len(self.events),
            events_resolved=events_resolved,
            changes_detected=changes_detected,
            notifications_sent=notifications_sent,
        )


def _make_quality_dedupe_key(event_id: str, sources) -> str:
    material = event_id + "|" + "|".join(item.url for item in sources[:3])
    return sha256(material.encode("utf-8")).hexdigest()[:16]
