"""零散的解析小工具。"""

from __future__ import annotations

import re
from datetime import datetime, timedelta

_DURATION = re.compile(r"(?:(\d+)\s*天)?\s*(?:(\d+)\s*小时)?\s*(?:(\d+)\s*分)?\s*(?:(\d+)\s*秒)?")


def duration_seconds(text: str) -> int | None:
    """把「剩余20小时26分钟」「1天3小时」这类中文时长转成秒。"""
    if not text:
        return None
    text = text.replace("剩余", "").strip()
    m = _DURATION.search(text)
    if not m or not any(m.groups()):
        return None
    days, hours, minutes, seconds = (int(g or 0) for g in m.groups())
    return days * 86400 + hours * 3600 + minutes * 60 + seconds


def deadline_from(duration_text: str, now: datetime | None = None) -> datetime | None:
    """根据「剩余X」推算绝对截止时间（±1 分钟的近似值）。"""
    secs = duration_seconds(duration_text)
    if secs is None:
        return None
    return (now or datetime.now()) + timedelta(seconds=secs)


_DATE_FORMATS = (
    "%Y-%m-%d %H:%M:%S",
    "%Y-%m-%d %H:%M",
    "%Y-%m-%d",
    "%m-%d %H:%M",
    "%m月%d日 %H:%M",
)


def parse_datetime(text: str, *, default_year: int | None = None) -> datetime | None:
    text = (text or "").strip()
    if not text:
        return None
    for fmt in _DATE_FORMATS:
        try:
            value = datetime.strptime(text, fmt)
        except ValueError:
            continue
        if "%Y" not in fmt:
            value = value.replace(year=default_year or datetime.now().year)
        return value
    return None


def gather_time(text: str, labels: list[str]) -> datetime | None:
    """在详情页正文里按标签找时间，如「截止时间：2026-11-05 12:34」。"""
    for label in labels:
        m = re.search(
            label + r"\s*[:：]?\s*(\d{4}-\d{1,2}-\d{1,2}[ T]\d{1,2}:\d{2}(?::\d{2})?)",
            text,
        )
        if m:
            value = parse_datetime(m.group(1).replace("T", " "))
            if value:
                return value
    return None


def squash(text: str) -> str:
    return re.sub(r"\s+", " ", text or "").strip()
