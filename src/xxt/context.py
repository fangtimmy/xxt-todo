"""课程上下文：workEnc / examEnc / stuenc / openc。

这几个值每门课都要额外请求一次才能拿到，只用于拼「桌面版」直达链接和按需
抓详情，所以缓存到磁盘，默认 30 分钟。
"""

from __future__ import annotations

import re

from . import cache, links
from .client import Client
from .models import Course

CTX_KEYS = ("workEnc", "examEnc", "enc", "openc")
DEFAULT_TTL = 30 * 60


def _input_value(html: str, element_id: str) -> str:
    m = re.search(
        r"<input[^>]*id=[\"']" + re.escape(element_id) + r"[\"'][^>]*value=[\"']([^\"']*)",
        html,
        re.I,
    )
    if not m:
        m = re.search(
            r"<input[^>]*value=[\"']([^\"']*)[\"'][^>]*id=[\"']" + re.escape(element_id),
            html,
            re.I,
        )
    return (m.group(1) if m else "").strip()


def fetch(client: Client, course: Course, *, use_cache: bool = True, ttl: float = DEFAULT_TTL) -> dict:
    if use_cache:
        cached = cache.get("ctx", course.key, ttl)
        if cached:
            return dict(cached)

    html = client.get_text(
        f"{links.MOOC1}/visit/stucoursemiddle",
        params={
            "courseid": course.course_id,
            "clazzid": course.class_id,
            "cpi": course.cpi,
            "ismooc2": 1,
            "v": 2,
        },
    )
    ctx = {k: _input_value(html, k) for k in CTX_KEYS}
    # 兜底：中间页 302 到 stu 页时 enc 也会出现在 URL 里
    m = re.search(r"[?&]enc=([0-9a-f]{32})", html)
    if not ctx["enc"] and m:
        ctx["enc"] = m.group(1)
    if any(ctx.values()):
        cache.set("ctx", course.key, ctx)
    return ctx
