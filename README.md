# Event Monitor

Search-quality based event monitoring for recurring schedule checks.

## What it does

- Registers events from natural language
- Estimates official domains for each event
- Reviews search results and ranks source quality
- Extracts date-like raw text snippets for manual reading
- Sends update notifications (`console`, `slack`, `email`)
- Generates a compact markdown dashboard

## Quick start

```bash
cp .env.example .env
# fill required values in .env (SERPAPI_API_KEY, optional notify channel settings)

python3 -m event_monitor.main register-event --text "이벤트: 빅분기 가장 빠른 접수 일정"
python3 -m event_monitor.main run-once --refresh-dashboard --dashboard-output reports/event_dashboard.md
```

## CLI

```bash
python3 -m event_monitor.main register-event --text "<natural language>"
python3 -m event_monitor.main update-event --event-id <event_id> --text "<natural language>"
python3 -m event_monitor.main list-events
python3 -m event_monitor.main run-once --refresh-dashboard
python3 -m event_monitor.main run-forever --refresh-dashboard
python3 -m event_monitor.main dashboard --output reports/event_dashboard.md
python3 -m event_monitor.main compact-schema
```

## Dashboard

Generated at `reports/event_dashboard.md` with:
- reviewed time
- best source and score
- date hints
- top sources and domain candidates

## Configuration

See `.env.example` for all variables.

Required for search:
- `SERPAPI_API_KEY`

For email notification:
- `EVENT_MONITOR_NOTIFY_CHANNEL=email`
- `EVENT_MONITOR_SMTP_HOST`
- `EVENT_MONITOR_SMTP_PORT`
- `EVENT_MONITOR_SMTP_USERNAME`
- `EVENT_MONITOR_SMTP_PASSWORD`
- `EVENT_MONITOR_MAIL_FROM`
- `EVENT_MONITOR_MAIL_TO`

## Tests

```bash
python3 -m unittest discover -s tests -p "test_*.py"
```

## Project structure

```text
event_monitor/
  capabilities/    # adapters: search/fetch/storage/notify/scheduler
  domain/          # domain logic: discovery/review/date-text/dashboard
  main.py          # CLI entrypoint
tests/             # unit tests
config/            # example event config
```

