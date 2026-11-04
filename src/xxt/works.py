"""作业：列表 + 截止时间补齐。"""

from __future__ import annotations

import re
from urllib.parse import parse_qs, urlparse

from selectolax.lexbor import LexborHTMLParser as HTMLParser

from . import links
from . import parse as pu
from .client import Client
from .models import Course, Kind, Status, Task

LIST_URL = f"{links.MOOC1_API}/phone/moocAnalysis/workList"
DESKTOP_LIST = f"{links.MOOC1}/mooc-ans/mooc2/work/list"

# 手机版列表里的 status 属性：1 未交 / 2 已过期 / 3 待批阅 / 4 已完成
_STATUS_BY_CODE = {
    "1": Status.TODO,
    "2": Status.EXPIRED,
    "3": Status.SUBMITTED,
    "4": Status.GRADED,
}


def _infer_status(text: str) -> Status:
    text = text or ""
    if "待互" in text:
        return Status.PEER
    if "待批" in text:
        return Status.SUBMITTED
    if "已完成" in text or "已批" in text or "已互" in text:
        return Status.GRADED
    if "过期" in text:
        return Status.EXPIRED
    if "未交" in text or "未提交" in text:
        return Status.TODO
    return Status.UNKNOWN


def _attrs(data: str) -> tuple[str, str]:
    """从 dt[data] 里取 taskrefId 与 enc_task。"""
    query = parse_qs(urlparse(data).query)
    return (query.get("taskrefId", [""])[0], query.get("enc_task", [""])[0])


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

    for node in tree.css("dt[data]"):
        data = node.attributes.get("data") or ""
        title_node = node.css_first("h3")
        title = pu.squash(title_node.text() if title_node else "")
        if not title:
            continue
        taskref_id, enc_task = _attrs(data)
        published_node = node.css_first("p")
        published = pu.parse_datetime(pu.squash(published_node.text() if published_node else ""))

        right = node.css_first("span")
        status_text = pu.squash(right.text() if right else "")
        code = (node.attributes.get("status") or "").strip()
        status = _STATUS_BY_CODE.get(code) or _infer_status(status_text)

        score = ""
        if status == Status.GRADED and re.fullmatch(r"\d+(?:\.\d+)?", status_text or ""):
            score = status_text

        tasks.append(
            Task(
                kind=Kind.WORK,
                course=course,
                title=title,
                status=status,
                status_text=status_text,
                ref=taskref_id,
                published=published,
                score=score,
                url=links.work(course, taskref_id, enc_task),
                extra={"enc_task": enc_task, "code": code},
            )
        )
    return tasks


def enrich_deadlines(client: Client, course: Course, tasks: list[Task], work_enc: str = "") -> None:
    """用桌面版列表页补「剩余时间」。

    手机版列表不带截止时间，桌面版的 li.time 里有「剩余X小时Y分钟」。
    两个页面的 taskrefId 与 workId 是同一个数字，可以直接对齐。
    """
    pending = [t for t in tasks if t.status in (Status.TODO, Status.SUBMITTED)]
    if not pending or not work_enc:
        return

    html = client.get_text(
        DESKTOP_LIST,
        params={
            "courseId": course.course_id,
            "classId": course.class_id,
            "cpi": course.cpi,
            "enc": work_enc,
            "pageNum": 1,
        },
    )
    tree = HTMLParser(html)
    by_id: dict[str, tuple[str, str]] = {}
    for node in tree.css("li[data]"):
        query = parse_qs(urlparse(node.attributes.get("data") or "").query)
        work_id = query.get("workId", [""])[0]
        time_node = node.css_first(".time")
        remaining_text = pu.squash(time_node.text() if time_node else "")
        by_id[work_id] = (remaining_text, query.get("answerId", [""])[0])

    for task in tasks:
        info = by_id.get(task.ref)
        if not info:
            continue
        remaining_text, answer_id = info
        if answer_id:
            task.extra["answerId"] = answer_id
        if remaining_text:
            task.remaining = pu.duration_seconds(remaining_text)
            task.deadline = pu.deadline_from(remaining_text)
            task.extra["remaining_text"] = remaining_text
