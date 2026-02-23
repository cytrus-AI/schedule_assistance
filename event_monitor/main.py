from __future__ import annotations

import argparse
import logging
from pathlib import Path

from event_monitor.capabilities.fetch_adapter import HttpFetchAdapter
from event_monitor.capabilities.notify_adapter import ConsoleNotifyAdapter, EmailNotifyAdapter, SlackWebhookNotifyAdapter
from event_monitor.capabilities.scheduler_adapter import IntervalScheduler
from event_monitor.capabilities.search_adapter import NoopSearchAdapter, SerpApiSearchAdapter
from event_monitor.capabilities.storage_adapter import SQLiteStorageAdapter
from event_monitor.config import AppConfig, load_app_config, load_events
from event_monitor.domain.dashboard import render_dashboard, write_dashboard
from event_monitor.domain.domain_discovery import discover_official_domains
from event_monitor.domain.event_registry import format_event_brief, merge_event_update, parse_event_from_text
from event_monitor.models import EventConfig
from event_monitor.orchestrator import EventScheduleOrchestrator

logger = logging.getLogger(__name__)


def build_orchestrator(cfg: AppConfig, events: list[EventConfig], storage_adapter: SQLiteStorageAdapter) -> EventScheduleOrchestrator:
    search_adapter = _build_search_adapter(cfg)
    fetch_adapter = HttpFetchAdapter(
        user_agent=cfg.user_agent,
        timeout_seconds=cfg.fetch_timeout_seconds,
        max_bytes=cfg.fetch_max_bytes,
    )

    if cfg.notify_channel == "slack" and cfg.slack_webhook_url:
        notify_adapter = SlackWebhookNotifyAdapter(cfg.slack_webhook_url)
    elif cfg.notify_channel == "email" and cfg.smtp_host and cfg.mail_from and cfg.mail_to:
        notify_adapter = EmailNotifyAdapter(
            smtp_host=cfg.smtp_host,
            smtp_port=cfg.smtp_port,
            smtp_username=cfg.smtp_username,
            smtp_password=cfg.smtp_password,
            mail_from=cfg.mail_from,
            mail_to=cfg.mail_to,
            use_tls=cfg.smtp_use_tls,
            use_ssl=cfg.smtp_use_ssl,
        )
    else:
        notify_adapter = ConsoleNotifyAdapter()

    return EventScheduleOrchestrator(
        events=events,
        min_confidence=cfg.min_confidence,
        notify_channel=cfg.notify_channel,
        search_adapter=search_adapter,
        fetch_adapter=fetch_adapter,
        storage_adapter=storage_adapter,
        notify_adapter=notify_adapter,
    )


def _build_search_adapter(cfg: AppConfig):
    if cfg.search_provider.lower() == "serpapi":
        return SerpApiSearchAdapter(cfg.serpapi_api_key, timeout_seconds=cfg.fetch_timeout_seconds)
    return NoopSearchAdapter()


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Periodic event schedule monitor")
    sub = parser.add_subparsers(dest="command", required=True)

    run_once = sub.add_parser("run-once")
    run_once.add_argument("--events-file", default="config/events.example.json")
    run_once.add_argument("--dry-run", action="store_true")
    run_once.add_argument("--refresh-dashboard", action="store_true")
    run_once.add_argument("--dashboard-output", default="reports/event_dashboard.md")
    run_once.add_argument("--log-level", default="INFO")

    run_forever = sub.add_parser("run-forever")
    run_forever.add_argument("--events-file", default="config/events.example.json")
    run_forever.add_argument("--dry-run", action="store_true")
    run_forever.add_argument("--interval-minutes", type=int, default=0)
    run_forever.add_argument("--refresh-dashboard", action="store_true")
    run_forever.add_argument("--dashboard-output", default="reports/event_dashboard.md")
    run_forever.add_argument("--log-level", default="INFO")

    register = sub.add_parser("register-event")
    register.add_argument("--text", required=True)
    register.add_argument("--log-level", default="INFO")

    update = sub.add_parser("update-event")
    update.add_argument("--event-id", required=True)
    update.add_argument("--text", required=True)
    update.add_argument("--log-level", default="INFO")

    list_events = sub.add_parser("list-events")
    list_events.add_argument("--log-level", default="INFO")

    dashboard = sub.add_parser("dashboard")
    dashboard.add_argument("--output", default="reports/event_dashboard.md")
    dashboard.add_argument("--log-level", default="INFO")

    import_events = sub.add_parser("import-events")
    import_events.add_argument("--events-file", default="config/events.example.json")
    import_events.add_argument("--log-level", default="INFO")

    compact = sub.add_parser("compact-schema")
    compact.add_argument("--log-level", default="INFO")

    return parser.parse_args()


def _configure_logging(level_name: str) -> None:
    logging.basicConfig(
        level=getattr(logging, level_name.upper(), logging.INFO),
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )


def _load_events_for_run(storage_adapter: SQLiteStorageAdapter, events_file: str) -> list[EventConfig]:
    events = storage_adapter.list_events()
    if events:
        return events

    fallback = Path(events_file)
    if fallback.exists():
        loaded = load_events(str(fallback))
        for event in loaded:
            storage_adapter.upsert_event(event)
        return loaded
    return []


def _refresh_dashboard(storage_adapter: SQLiteStorageAdapter, output_path: str) -> None:
    rows = storage_adapter.list_dashboard_rows()
    markdown = render_dashboard(rows)
    write_dashboard(output_path, markdown)
    logger.info("Dashboard updated: %s", output_path)


def main() -> None:
    args = parse_args()
    _configure_logging(args.log_level)

    cfg = load_app_config()
    storage_adapter = SQLiteStorageAdapter(cfg.sqlite_path)

    if args.command == "register-event":
        event = parse_event_from_text(args.text, default_timezone=cfg.timezone)
        if not event.trusted_domains:
            discovered = discover_official_domains(event, _build_search_adapter(cfg))
            if discovered:
                event = EventConfig(
                    event_id=event.event_id,
                    name=event.name,
                    query=event.query,
                    trusted_domains=discovered,
                    seed_urls=event.seed_urls,
                    timezone=event.timezone,
                    recency_days=event.recency_days,
                    max_results=event.max_results,
                )
        storage_adapter.upsert_event(event)
        print(f"registered: {format_event_brief(event)}")
        return

    if args.command == "update-event":
        current = storage_adapter.get_event(args.event_id)
        if not current:
            raise SystemExit(f"event not found: {args.event_id}")
        updated = merge_event_update(current, args.text, default_timezone=cfg.timezone)
        if not updated.trusted_domains:
            discovered = discover_official_domains(updated, _build_search_adapter(cfg))
            if discovered:
                updated = EventConfig(
                    event_id=updated.event_id,
                    name=updated.name,
                    query=updated.query,
                    trusted_domains=discovered,
                    seed_urls=updated.seed_urls,
                    timezone=updated.timezone,
                    recency_days=updated.recency_days,
                    max_results=updated.max_results,
                )
        storage_adapter.upsert_event(updated)
        print(f"updated: {format_event_brief(updated)}")
        return

    if args.command == "list-events":
        events = storage_adapter.list_events()
        if not events:
            print("no events")
            return
        for event in events:
            print(format_event_brief(event))
        return

    if args.command == "import-events":
        events = load_events(args.events_file)
        for event in events:
            storage_adapter.upsert_event(event)
        print(f"imported {len(events)} events from {args.events_file}")
        return

    if args.command == "compact-schema":
        storage_adapter.compact_schema()
        print("schema compacted: removed legacy tables and vacuumed database")
        return

    if args.command == "dashboard":
        _refresh_dashboard(storage_adapter, args.output)
        return

    events = _load_events_for_run(storage_adapter, args.events_file)
    if not events:
        logger.warning("No events to process. Register with `register-event` first.")
        if getattr(args, "refresh_dashboard", False):
            _refresh_dashboard(storage_adapter, args.dashboard_output)
        return

    orchestrator = build_orchestrator(cfg, events, storage_adapter)

    if args.command == "run-once":
        summary = orchestrator.run_once(dry_run=args.dry_run)
        logger.info("Run summary: %s", summary)
        if args.refresh_dashboard:
            _refresh_dashboard(storage_adapter, args.dashboard_output)
        return

    interval = args.interval_minutes if args.interval_minutes > 0 else cfg.interval_minutes
    scheduler = IntervalScheduler(interval_minutes=interval)

    def loop_once() -> None:
        summary = orchestrator.run_once(dry_run=args.dry_run)
        logger.info("Run summary: %s", summary)
        if args.refresh_dashboard:
            _refresh_dashboard(storage_adapter, args.dashboard_output)

    scheduler.run_forever(loop_once)


if __name__ == "__main__":
    main()
