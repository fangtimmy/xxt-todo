"""收件箱（notice.chaoxing.com）。

type=2 是「收到的」，type=1 是「我发出的」。返回体里既有纯文本通知，
也可能带 `attachment`（一段 JSON 字符串），里面的 att_web.url 就是作业/审批的直达链接。
"""

from __future__ import annotations

import json

from . import links
from .client import Client, XxtError
from .models import Notice

LIST_URL = f"{links.NOTICE}/mobile/notice/getNoticeList"


def _attachment_url(raw: str) -> tuple[str, str]:
    if not raw:
        return "", ""
    try:
        items = json.loads(raw)
    except ValueError:
        return "", ""
    for item in items or []:
        att = (item or {}).get("att_web") or {}
        url = att.get("url") or ""
        title = att.get("title") or ""
        if url:
            return url, title
    return "", ""


def fetch(client: Client, *, box: str = "received", limit: int = 20) -> list[Notice]:
    notice_type = 1 if box == "sent" else 2
    data = client.get_json(
        LIST_URL,
        params={"type": notice_type, "tag": ""},
        referer=f"{links.NOTICE}/pc/notice/myNotice",
    )
    if not isinstance(data, dict):
        raise XxtError("收件箱返回格式异常")
    raw_list = ((data.get("notices") or {}).get("list")) or []

    out: list[Notice] = []
    for item in raw_list[:limit]:
        url, attachment_title = _attachment_url(item.get("attachment") or "")
        out.append(
            Notice(
                title=(item.get("title") or "").strip(),
                content=(item.get("content") or "").replace("\r", "\n").strip(),
                time=(item.get("completeTime") or item.get("sendTime") or "").strip(),
                sender=(item.get("createrName") or "").strip(),
                read=str(item.get("isread", 1)) == "1",
                url=url or (item.get("sourceUrl") or ""),
                folder=(item.get("tag") or "").strip(),
                attachment_title=attachment_title,
            )
        )
    return out


def check_login(client: Client) -> bool:
    try:
        data = client.post_form(
            f"{links.NOTICE}/mobile/notice/checkLogin",
            data={"wxsn": ""},
            referer=f"{links.NOTICE}/pc/notice/myNotice",
        )
    except XxtError:
        return False
    return bool(isinstance(data, dict) and data.get("result") == 1)
