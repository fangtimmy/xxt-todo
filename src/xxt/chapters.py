"""章节树 + 任务点完成情况。"""

from __future__ import annotations

import re

from selectolax.lexbor import LexborHTMLParser as HTMLParser

from . import links
from . import parse as pu
from .client import Client
from .models import Chapter, Course

PAGE_URL = f"{links.MOOC2_ANS}/mooc2-ans/mycourse/studentcourse"


def _chapter_state(task_node) -> tuple[bool | None, str]:
    """返回 (是否完成, 进度文本)。"""
    if task_node is None:
        return None, ""
    tips = task_node.css_first(".bntHoverTips")
    tips_text = pu.squash(tips.text()) if tips else ""
    if "已完成" in tips_text:
        return True, "已完成"
    if "解锁" in tips_text:
        return False, tips_text
    jindu = task_node.css_first(".catalog_jindu")
    if jindu is not None:
        # 这里只给「已完成任务点数」，页面不给总数。所以「0」既可能是
        # 「一个都没做」也可能是「压根没有任务点」——先记成未知，
        # 由调用方用课程级 publishJobNum 来裁决。
        text = pu.squash(jindu.text())
        return None, text or "未完成"
    if tips_text:
        return False, tips_text
    return False, "未完成"


def _depth(node) -> int:
    depth = 0
    parent = node.parent
    while parent is not None:
        classes = parent.attributes.get("class") or ""
        if "catalog_level" in classes:
            depth += 1
        parent = parent.parent
    return depth


def fetch(
    client: Client,
    course: Course,
    *,
    has_job_points: bool | None = None,
) -> tuple[list[Chapter], dict]:
    """返回 (章节点列表, meta)。

    meta 里带 stuenc（拼章节点直达链接要用）和课程页上的整体进度文本。

    has_job_points 为 False 时（课程没有任何任务点），只有明确写着「已完成」
    的节点才算完成，其余一律记为未知，避免把「没有任务点」误报成「未完成」。
    """
    html = client.get_text(
        PAGE_URL,
        params={"courseid": course.course_id, "clazzid": course.class_id, "cpi": course.cpi, "ut": "s"},
        referer=links.course_home(course),
    )
    return parse(html, course, has_job_points=has_job_points)


def parse(html: str, course: Course, *, has_job_points: bool | None = None) -> tuple[list[Chapter], dict]:
    tree = HTMLParser(html)

    m = re.search(r"var\s+enc\s*=\s*[\"']([0-9a-f]{32})[\"']", html)
    stuenc = m.group(1) if m else ""
    m2 = re.search(r"已完成任务点\s*[:：]?\s*(\d+)\s*/\s*(\d+)", pu.squash(tree.body.text() if tree.body else ""))
    progress_text = f"{m2.group(1)}/{m2.group(2)}" if m2 else ""

    chapters: list[Chapter] = []
    for unit in tree.css("div.chapter_unit"):
        section = ""
        for node in unit.css("div.chapter_item"):
            raw_id = (node.attributes.get("id") or "").strip()
            name_node = node.css_first(".catalog_name")
            title = pu.squash(name_node.text() if name_node else "")
            if not raw_id:
                section = title
                continue
            if not title:
                title = pu.squash(node.attributes.get("title") or "")
            knowledge_id = raw_id[3:] if raw_id.startswith("cur") else raw_id
            done, progress = _chapter_state(node.css_first(".catalog_task"))
            if done is None and progress and has_job_points:
                # 课程确实有任务点，而这个节点没有「已完成」，那就是没做完
                done = False
            elif done is False and has_job_points is False:
                done = None
            chapters.append(
                Chapter(
                    course=course,
                    knowledge_id=knowledge_id,
                    title=title,
                    section=section,
                    level=_depth(node),
                    done=done,
                    progress=progress,
                    url=links.chapter(course, knowledge_id, stuenc),
                )
            )

    meta = {"stuenc": stuenc, "progress_text": progress_text, "page_url": links.course_home(course)}
    return chapters, meta
