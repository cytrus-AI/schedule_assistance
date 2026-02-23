from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path

from event_monitor.models import EventConfig


@dataclass(frozen=True)
class AppConfig:
    timezone: str
    interval_minutes: int
    min_confidence: float
    sqlite_path: str
    search_provider: str
    serpapi_api_key: str
    fetch_timeout_seconds: int
    fetch_max_bytes: int
    user_agent: str
    notify_channel: str
    slack_webhook_url: str
    smtp_host: str
    smtp_port: int
    smtp_username: str
    smtp_password: str
    mail_from: str
    mail_to: str
    smtp_use_tls: bool
    smtp_use_ssl: bool


def load_app_config() -> AppConfig:
    return AppConfig(
        timezone=os.getenv("EVENT_MONITOR_TIMEZONE", "Asia/Seoul"),
        interval_minutes=int(os.getenv("EVENT_MONITOR_INTERVAL_MINUTES", "1440")),
        min_confidence=float(os.getenv("EVENT_MONITOR_MIN_CONFIDENCE", "0.55")),
        sqlite_path=os.getenv("EVENT_MONITOR_SQLITE_PATH", "data/event_monitor.db"),
        search_provider=os.getenv("EVENT_MONITOR_SEARCH_PROVIDER", "serpapi"),
        serpapi_api_key=os.getenv("SERPAPI_API_KEY", ""),
        fetch_timeout_seconds=int(os.getenv("EVENT_MONITOR_FETCH_TIMEOUT_SECONDS", "12")),
        fetch_max_bytes=int(os.getenv("EVENT_MONITOR_FETCH_MAX_BYTES", str(2 * 1024 * 1024))),
        user_agent=os.getenv(
            "EVENT_MONITOR_USER_AGENT",
            "event-monitor-bot/0.1 (+https://example.local)",
        ),
        notify_channel=os.getenv("EVENT_MONITOR_NOTIFY_CHANNEL", "console"),
        slack_webhook_url=os.getenv("SLACK_WEBHOOK_URL", ""),
        smtp_host=os.getenv("EVENT_MONITOR_SMTP_HOST", ""),
        smtp_port=int(os.getenv("EVENT_MONITOR_SMTP_PORT", "587")),
        smtp_username=os.getenv("EVENT_MONITOR_SMTP_USERNAME", ""),
        smtp_password=os.getenv("EVENT_MONITOR_SMTP_PASSWORD", ""),
        mail_from=os.getenv("EVENT_MONITOR_MAIL_FROM", ""),
        mail_to=os.getenv("EVENT_MONITOR_MAIL_TO", ""),
        smtp_use_tls=os.getenv("EVENT_MONITOR_SMTP_USE_TLS", "true").lower() in {"1", "true", "yes"},
        smtp_use_ssl=os.getenv("EVENT_MONITOR_SMTP_USE_SSL", "false").lower() in {"1", "true", "yes"},
    )


def load_events(path: str) -> list[EventConfig]:
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    events = []
    for item in raw.get("events", []):
        events.append(
            EventConfig(
                event_id=item["event_id"],
                name=item["name"],
                query=item.get("query", item["name"]),
                trusted_domains=item.get("trusted_domains", []),
                seed_urls=item.get("seed_urls", []),
                timezone=item.get("timezone", "Asia/Seoul"),
                recency_days=int(item.get("recency_days", 30)),
                max_results=int(item.get("max_results", 5)),
            )
        )
    return events
