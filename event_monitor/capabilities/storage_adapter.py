from __future__ import annotations

import json
import sqlite3
from abc import ABC, abstractmethod
from datetime import datetime
from pathlib import Path

from event_monitor.models import EventConfig


class StorageAdapter(ABC):
    @abstractmethod
    def list_events(self) -> list[EventConfig]:
        raise NotImplementedError

    @abstractmethod
    def get_event(self, event_id: str) -> EventConfig | None:
        raise NotImplementedError

    @abstractmethod
    def upsert_event(self, event: EventConfig) -> None:
        raise NotImplementedError

    @abstractmethod
    def has_notification(self, event_id: str, dedupe_key: str) -> bool:
        raise NotImplementedError

    @abstractmethod
    def save_notification(self, event_id: str, dedupe_key: str, status: str, message_id: str) -> None:
        raise NotImplementedError

    @abstractmethod
    def list_dashboard_rows(self) -> list[dict]:
        raise NotImplementedError

    @abstractmethod
    def compact_schema(self) -> None:
        raise NotImplementedError

    @abstractmethod
    def save_quality_report(
        self,
        event_id: str,
        report_text: str,
        top_sources: list[str],
        domain_candidates: list[str],
        best_source: str,
        best_score: float,
        date_hints: list[str],
        updated_at: str,
    ) -> None:
        raise NotImplementedError


class SQLiteStorageAdapter(StorageAdapter):
    def __init__(self, db_path: str) -> None:
        path = Path(db_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        self.db_path = str(path)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS events (
                    event_id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    query TEXT NOT NULL,
                    trusted_domains TEXT NOT NULL,
                    seed_urls TEXT NOT NULL,
                    timezone TEXT NOT NULL,
                    recency_days INTEGER NOT NULL,
                    max_results INTEGER NOT NULL,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                );

                CREATE TABLE IF NOT EXISTS notifications (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    event_id TEXT NOT NULL,
                    dedupe_key TEXT NOT NULL,
                    status TEXT NOT NULL,
                    message_id TEXT NOT NULL,
                    sent_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    UNIQUE(event_id, dedupe_key)
                );

                CREATE TABLE IF NOT EXISTS quality_reports (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    event_id TEXT NOT NULL,
                    report_text TEXT NOT NULL,
                    top_sources TEXT NOT NULL,
                    domain_candidates TEXT NOT NULL,
                    best_source TEXT NOT NULL DEFAULT '',
                    best_score REAL NOT NULL DEFAULT 0,
                    date_hints TEXT NOT NULL DEFAULT '[]',
                    updated_at TEXT NOT NULL,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                );
                """
            )
        self._ensure_quality_report_columns()

    def _ensure_quality_report_columns(self) -> None:
        with self._connect() as conn:
            cols = {
                row["name"]
                for row in conn.execute("PRAGMA table_info(quality_reports)").fetchall()
            }
            if "best_source" not in cols:
                conn.execute("ALTER TABLE quality_reports ADD COLUMN best_source TEXT NOT NULL DEFAULT ''")
            if "best_score" not in cols:
                conn.execute("ALTER TABLE quality_reports ADD COLUMN best_score REAL NOT NULL DEFAULT 0")
            if "date_hints" not in cols:
                conn.execute("ALTER TABLE quality_reports ADD COLUMN date_hints TEXT NOT NULL DEFAULT '[]'")

    def list_events(self) -> list[EventConfig]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT event_id, name, query, trusted_domains, seed_urls, timezone, recency_days, max_results
                FROM events
                ORDER BY event_id ASC
                """
            ).fetchall()
            return [self._row_to_event(row) for row in rows]

    def get_event(self, event_id: str) -> EventConfig | None:
        with self._connect() as conn:
            row = conn.execute(
                """
                SELECT event_id, name, query, trusted_domains, seed_urls, timezone, recency_days, max_results
                FROM events
                WHERE event_id = ?
                LIMIT 1
                """,
                (event_id,),
            ).fetchone()
            if not row:
                return None
            return self._row_to_event(row)

    def upsert_event(self, event: EventConfig) -> None:
        now = datetime.utcnow().isoformat()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO events
                (event_id, name, query, trusted_domains, seed_urls, timezone, recency_days, max_results, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(event_id) DO UPDATE SET
                    name = excluded.name,
                    query = excluded.query,
                    trusted_domains = excluded.trusted_domains,
                    seed_urls = excluded.seed_urls,
                    timezone = excluded.timezone,
                    recency_days = excluded.recency_days,
                    max_results = excluded.max_results,
                    updated_at = excluded.updated_at
                """,
                (
                    event.event_id,
                    event.name,
                    event.query,
                    json.dumps(event.trusted_domains, ensure_ascii=False),
                    json.dumps(event.seed_urls, ensure_ascii=False),
                    event.timezone,
                    int(event.recency_days),
                    int(event.max_results),
                    now,
                ),
            )

    def has_notification(self, event_id: str, dedupe_key: str) -> bool:
        with self._connect() as conn:
            row = conn.execute(
                """
                SELECT 1 FROM notifications
                WHERE event_id = ? AND dedupe_key = ?
                LIMIT 1
                """,
                (event_id, dedupe_key),
            ).fetchone()
            return row is not None

    def save_notification(self, event_id: str, dedupe_key: str, status: str, message_id: str) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT OR IGNORE INTO notifications
                (event_id, dedupe_key, status, message_id)
                VALUES (?, ?, ?, ?)
                """,
                (event_id, dedupe_key, status, message_id),
            )

    def list_dashboard_rows(self) -> list[dict]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT
                    e.event_id,
                    e.name,
                    e.query,
                    e.timezone,
                    e.updated_at AS event_updated_at,
                    qr.report_text AS latest_report_text,
                    qr.top_sources AS latest_top_sources,
                    qr.domain_candidates AS latest_domain_candidates,
                    qr.best_source AS latest_best_source,
                    qr.best_score AS latest_best_score,
                    qr.date_hints AS latest_date_hints,
                    qr.updated_at AS latest_reviewed_at
                FROM events e
                LEFT JOIN (
                    SELECT q1.*
                    FROM quality_reports q1
                    INNER JOIN (
                        SELECT event_id, MAX(id) AS max_id
                        FROM quality_reports
                        GROUP BY event_id
                    ) q2 ON q1.event_id = q2.event_id AND q1.id = q2.max_id
                ) qr ON qr.event_id = e.event_id
                ORDER BY e.event_id ASC
                """
            ).fetchall()
            out = []
            for row in rows:
                item = dict(row)
                item["latest_top_sources"] = json.loads(item["latest_top_sources"]) if item.get("latest_top_sources") else []
                item["latest_domain_candidates"] = (
                    json.loads(item["latest_domain_candidates"]) if item.get("latest_domain_candidates") else []
                )
                item["latest_date_hints"] = json.loads(item["latest_date_hints"]) if item.get("latest_date_hints") else []
                out.append(item)
            return out

    def compact_schema(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                DROP TABLE IF EXISTS snapshots;
                DROP TABLE IF EXISTS history;
                DROP TABLE IF EXISTS temp_quality_reports;
                DROP TABLE IF EXISTS temp_notifications;
                DROP TABLE IF EXISTS temp_events;
                VACUUM;
                """
            )

    def save_quality_report(
        self,
        event_id: str,
        report_text: str,
        top_sources: list[str],
        domain_candidates: list[str],
        best_source: str,
        best_score: float,
        date_hints: list[str],
        updated_at: str,
    ) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO quality_reports
                (event_id, report_text, top_sources, domain_candidates, best_source, best_score, date_hints, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    event_id,
                    report_text,
                    json.dumps(top_sources, ensure_ascii=False),
                    json.dumps(domain_candidates, ensure_ascii=False),
                    best_source,
                    float(best_score),
                    json.dumps(date_hints, ensure_ascii=False),
                    updated_at,
                ),
            )

    @staticmethod
    def _row_to_event(row: sqlite3.Row) -> EventConfig:
        trusted_domains = json.loads(row["trusted_domains"]) if row["trusted_domains"] else []
        seed_urls = json.loads(row["seed_urls"]) if row["seed_urls"] else []
        return EventConfig(
            event_id=row["event_id"],
            name=row["name"],
            query=row["query"],
            trusted_domains=trusted_domains,
            seed_urls=seed_urls,
            timezone=row["timezone"],
            recency_days=int(row["recency_days"]),
            max_results=int(row["max_results"]),
        )
