"""考试列表。"""

from __future__ import annotations

import re
from urllib.parse import parse_qs, urlparse

from selectolax.lexbor import LexborHTMLParser as HTMLParser

from . import links
from . import parse as pu
from .client import Client
from .models import Course, Kind, Status, Task

LIST_URL = f"{links.MOOC1_API}/phone/moocAnalysis/examList"

_STATUS_BY_CODE = {
    "1": Status.TODO,
    "2": Status.EXPIRED,
    "3": Status.SUBMITTED,
    "4": Status.GRADED,
}


def _infer_status(text: str) -> Status:
    text = text or ""
    if "待批" in text:
        return Status.SUBMITTED
    if "完成" in text or "已批" in text:
        return Status.GRADED
    if "过期" in text:
        return Status.EXPIRED
    if "未" in text or "待考" in text or "未开始" in text:
        return Status.TODO
    return Status.UNKNOWN


def fetch(client: Client, course: Course) -> list[Task]:
    html = client.get_text(
        LIST_URL,
        params={"courseId": course.course_id, "classId": course.class_id},
        referer=links.course_home(course),
    )
    return parse(html, course)


def parse(html: str, course: Course) -> list[Task]:
    tree = HTMLParser(html)
    tasks: list[Task] = []

    for row in tree.css("tr[data]"):
        data = row.attributes.get("data") or ""
        cells = [pu.squash(td.text()) for td in row.css("td")]
        title = pu.squash(row.attributes.get("title") or "") or (cells[0] if cells else "")
        if not title:
            continue

        query = parse_qs(urlparse(data).query)
        taskref_id = query.get("taskrefId", [""])[0]
        enc_task = query.get("enc_task", [""])[0]

        code = (row.attributes.get("status") or "").strip()
        status_text = cells[2] if len(cells) > 2 else ""
        status = _STATUS_BY_CODE.get(code) or _infer_status(status_text)

        raw_score = cells[1] if len(cells) > 1 else ""
        score = raw_score if re.fullmatch(r"\d+(?:\.\d+)?", raw_score or "") else ""

        tasks.append(
            Task(
                kind=Kind.EXAM,
                course=course,
                title=title,
                status=status,
                status_text=status_text,
                ref=taskref_id,
                score=score,
                url=links.exam(course, taskref_id, enc_task),
                extra={"enc_task": enc_task, "code": code},
            )
        )
    return tasks
