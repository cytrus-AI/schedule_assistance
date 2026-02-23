from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path


def render_dashboard(rows: list[dict], generated_at: datetime | None = None) -> str:
    now = generated_at or datetime.now(timezone.utc)
    reviewed_count = sum(1 for row in rows if row.get("latest_reviewed_at"))
    lines = [
        "# Event Monitor Dashboard",
        "",
        f"- Generated (UTC): {now:%Y-%m-%d %H:%M:%S}",
        f"- Events: {len(rows)}",
        f"- Reviewed: {reviewed_count}",
        "",
        "| Event | Reviewed (UTC) | Best Source | Score | Date Hints |",
        "|---|---|---|---:|---|",
    ]

    for row in rows:
        event_name = _trim(row.get("name", "-"), 36)
        reviewed_at = _fmt_time(row.get("latest_reviewed_at"))
        best_source = _trim(row.get("latest_best_source") or "-", 72)
        score = "-"
        if row.get("latest_best_score") is not None:
            score = f"{float(row['latest_best_score']):.2f}"
        hints = row.get("latest_date_hints") or []
        hint_text = _trim("; ".join(hints[:2]) if hints else "-", 120)

        lines.append(f"| {event_name} | {reviewed_at} | {best_source} | {score} | {hint_text} |")

    lines.extend(
        [
            "",
            "## Detail",
            "",
        ]
    )

    for row in rows:
        lines.append(f"### {row.get('name', '-')}")
        lines.append(f"- Event ID: `{row.get('event_id', '-')}`")
        lines.append(f"- Query: {_trim(row.get('query', '-'), 180)}")
        domains = row.get("latest_domain_candidates") or []
        lines.append(f"- Domain candidates: {', '.join(domains) if domains else '-'}")
        top_sources = row.get("latest_top_sources") or []
        lines.append(f"- Top sources: {', '.join(top_sources[:3]) if top_sources else '-'}")
        date_hints = row.get("latest_date_hints") or []
        lines.append(f"- Date hints: {', '.join(date_hints[:5]) if date_hints else '-'}")
        lines.append("")

    return "\n".join(lines)


def write_dashboard(path: str, markdown: str) -> None:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(markdown + "\n", encoding="utf-8")


def _fmt_time(value: str | None) -> str:
    if not value:
        return "-"
    return value[:16].replace("T", " ")


def _trim(value: str, limit: int) -> str:
    if len(value) <= limit:
        return value
    return value[: limit - 3] + "..."

