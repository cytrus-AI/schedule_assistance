from __future__ import annotations

import logging
from abc import ABC, abstractmethod
from datetime import datetime, timezone
from html.parser import HTMLParser
from urllib.request import Request, urlopen

from event_monitor.models import FetchedDocument

logger = logging.getLogger(__name__)


class FetchAdapter(ABC):
    @abstractmethod
    def fetch(self, url: str) -> FetchedDocument:
        raise NotImplementedError


class HttpFetchAdapter(FetchAdapter):
    def __init__(self, user_agent: str, timeout_seconds: int, max_bytes: int) -> None:
        self.user_agent = user_agent
        self.timeout_seconds = timeout_seconds
        self.max_bytes = max_bytes

    def fetch(self, url: str) -> FetchedDocument:
        now = datetime.now(timezone.utc)
        req = Request(url=url, headers={"User-Agent": self.user_agent})
        try:
            with urlopen(req, timeout=self.timeout_seconds) as resp:
                content_type = resp.headers.get("Content-Type", "application/octet-stream").lower()
                raw = resp.read(self.max_bytes)
        except Exception as exc:
            logger.warning("Fetch failed. url=%s err=%s", url, exc)
            return FetchedDocument(
                url=url,
                status="fetch_failed",
                content_type="",
                text="",
                fetched_at=now,
                error=str(exc),
            )

        if "html" in content_type:
            text = _extract_text_from_html(raw, content_type)
            status = "ok" if text else "parse_failed"
            return FetchedDocument(url=url, status=status, content_type=content_type, text=text, fetched_at=now)

        if "text/plain" in content_type:
            return FetchedDocument(
                url=url,
                status="ok",
                content_type=content_type,
                text=raw.decode("utf-8", errors="ignore"),
                fetched_at=now,
            )

        return FetchedDocument(
            url=url,
            status="unsupported_content",
            content_type=content_type,
            text="",
            fetched_at=now,
            error=f"Unsupported content type: {content_type}",
        )


class _HTMLTextParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.parts: list[str] = []
        self._skip_level = 0

    def handle_starttag(self, tag: str, attrs) -> None:
        if tag in {"script", "style", "noscript"}:
            self._skip_level += 1
        if tag in {"p", "div", "br", "li", "section", "article", "h1", "h2", "h3"}:
            self.parts.append("\n")

    def handle_endtag(self, tag: str) -> None:
        if tag in {"script", "style", "noscript"} and self._skip_level > 0:
            self._skip_level -= 1

    def handle_data(self, data: str) -> None:
        if self._skip_level == 0:
            text = data.strip()
            if text:
                self.parts.append(text)


def _extract_text_from_html(raw: bytes, content_type: str) -> str:
    charset = "utf-8"
    if "charset=" in content_type:
        charset = content_type.split("charset=", maxsplit=1)[1].split(";")[0].strip()
    decoded = raw.decode(charset, errors="ignore")
    parser = _HTMLTextParser()
    parser.feed(decoded)
    lines = [line.strip() for line in "\n".join(parser.parts).splitlines()]
    lines = [line for line in lines if line]
    return "\n".join(lines)

