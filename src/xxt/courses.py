"""课程列表。"""

from __future__ import annotations

import json

from . import links
from .client import AuthError, Client
from .models import Course


def fetch(client: Client) -> list[Course]:
    data = client.get_json(
        f"{links.MOOC1_API}/mycourse/backclazzdata",
        params={"view": "json", "getTchClazzType": "1", "mcode": ""},
    )
    if not isinstance(data, dict) or data.get("result") != 1:
        raise AuthError(
            "课程列表读取失败，cookie 大概率已失效（请重新从浏览器导出）。"
            f" 返回：{str(data)[:160]}"
        )

    out: list[Course] = []
    for channel in data.get("channelList") or []:
        content = channel.get("content")
        if isinstance(content, str):
            try:
                content = json.loads(content)
            except ValueError:
                continue
        if not isinstance(content, dict):
            continue

        cpi = str(content.get("cpi") or channel.get("cpi") or "")
        class_id = str(content.get("id") or channel.get("key") or "")
        if not class_id:
            continue
        retired = str(content.get("isretire", 0)) == "1"
        started = bool(content.get("isstart", True))
        end_date = str(content.get("endDate") or "")

        course_data = (content.get("course") or {}).get("data") or []
        if course_data:
            for item in course_data:
                course_id = str(item.get("id") or "")
                if not course_id:
                    continue
                out.append(
                    Course(
                        course_id=course_id,
                        class_id=class_id,
                        cpi=cpi,
                        name=str(item.get("name") or "").strip(),
                        teacher=str(item.get("teacherfactor") or "").strip(),
                        is_retired=retired,
                        is_started=started,
                        end_date=end_date,
                    )
                )
        else:
            # 教师视角 / 老结构：content.clazz[] 才是班级
            for clazz in content.get("clazz") or []:
                out.append(
                    Course(
                        course_id=str(content.get("id") or ""),
                        class_id=str(clazz.get("id") or ""),
                        cpi=cpi,
                        name=str(content.get("name") or "").strip(),
                        is_retired=retired,
                        is_started=started,
                        end_date=end_date,
                    )
                )

    seen: set[str] = set()
    uniq: list[Course] = []
    for course in out:
        if course.key in seen:
            continue
        seen.add(course.key)
        uniq.append(course)
    return uniq


def resolve(courses: list[Course], selector: str | int | None) -> list[Course]:
    """按序号（1 起）或名字片段挑课程；None 表示全部。"""
    if selector is None or selector == "":
        return courses
    text = str(selector).strip()
    if text.isdigit():
        idx = int(text) - 1
        if 0 <= idx < len(courses):
            return [courses[idx]]
    hits = [c for c in courses if text in c.name]
    return hits
