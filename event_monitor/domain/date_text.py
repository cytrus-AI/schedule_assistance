from __future__ import annotations

import re

DATE_LIKE_RE = re.compile(
    r"("
    r"\d{4}[./-]\d{1,2}[./-]\d{1,2}"
    r"|"
    r"\d{1,2}[./-]\d{1,2}"
    r"|"
    r"\d{1,2}\.\d{1,2}\s*~\s*\d{1,2}\.\d{1,2}"
    r"|"
    r"\d{1,2}월\s*\d{1,2}일"
    r"|"
    r"\d{4}\s*년\s*\d{1,2}\s*월\s*\d{1,2}\s*일"
    r")"
)

SCHEDULE_HINT_RE = re.compile(r"(일정|접수|예매|시험|오픈|발표|원서|필기|실기|마감)")


def extract_date_text_fragments(text: str, max_items: int = 4) -> list[str]:
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    picked: list[str] = []
    for line in lines:
        if not DATE_LIKE_RE.search(line):
            continue
        if not SCHEDULE_HINT_RE.search(line):
            continue
        compact = " ".join(line.split())
        if compact in picked:
            continue
        picked.append(compact[:220])
        if len(picked) >= max_items:
            break

    if picked:
        return picked

    # fallback: include any date-like lines even without schedule keywords.
    for line in lines:
        if DATE_LIKE_RE.search(line):
            compact = " ".join(line.split())
            if compact in picked:
                continue
            picked.append(compact[:220])
            if len(picked) >= max_items:
                break
    return picked

