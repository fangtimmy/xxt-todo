"""终端渲染（rich）与 JSON 序列化。"""

from __future__ import annotations

import json
import os
import sys
from datetime import datetime
from typing import Any, Iterable

from rich.console import Console
from rich.table import Table

from .models import Chapter, Course, CourseFile, Notice, Status, Task

def _width() -> int | None:
    """管道输出时 rich 默认按 80 列排版，表格会被挤成「考…」，这里放宽一点。"""
    explicit = os.environ.get("XXT_WIDTH") or os.environ.get("COLUMNS")
    if explicit and explicit.isdigit():
        return int(explicit)
    if not sys.stdout.isatty():
        return 140
    return None


console = Console(width=_width())
err_console = Console(stderr=True)


# ---------------------------------------------------------------- 序列化


def _dt(value: datetime | None) -> str:
    return value.strftime("%Y-%m-%d %H:%M") if value else ""


def course_dict(c: Course) -> dict:
    return {
        "course_id": c.course_id,
        "class_id": c.class_id,
        "cpi": c.cpi,
        "name": c.name,
        "teacher": c.teacher,
        "state": "已结课" if c.is_retired else ("进行中" if c.is_started else "未开始"),
        "end_date": c.end_date,
    }


def task_dict(t: Task) -> dict:
    return {
        "kind": t.kind.value,
        "course": t.course.name,
        "course_id": t.course.course_id,
        "title": t.title,
        "status": t.status.value,
        "status_text": t.status_text,
        "ref": t.ref,
        "deadline": _dt(t.deadline),
        "remaining_seconds": t.remaining,
        "score": t.score,
        "published": _dt(t.published),
        "url": t.url,
    }


def chapter_dict(ch: Chapter) -> dict:
    return {
        "course": ch.course.name,
        "knowledge_id": ch.knowledge_id,
        "section": ch.section,
        "title": ch.title,
        "level": ch.level,
        "done": ch.done,
        "progress": ch.progress,
        "url": ch.url,
    }


def file_dict(f: CourseFile) -> dict:
    return {
        "course": f.course.name,
        "name": f.name,
        "type": f.kind,
        "is_folder": f.is_folder,
        "size": f.size,
        "creator": f.creator,
        "created": f.created,
        "url": f.url,
    }


def notice_dict(n: Notice) -> dict:
    return {
        "title": n.title,
        "content": n.content,
        "time": n.time,
        "sender": n.sender,
        "read": n.read,
        "attachment": n.attachment_title,
        "url": n.url,
    }


def dump_json(payload: Any) -> None:
    console.print_json(json.dumps(payload, ensure_ascii=False, default=str))


# ---------------------------------------------------------------- 渲染


def _remaining(seconds: int | None) -> str:
    if seconds is None:
        return ""
    if seconds < 0:
        return "已过期"
    days, rem = divmod(seconds, 86400)
    hours, rem = divmod(rem, 3600)
    minutes = rem // 60
    if days:
        return f"{days}天{hours}小时"
    if hours:
        return f"{hours}小时{minutes}分"
    return f"{minutes}分钟"


def _status_style(status: Status) -> str:
    return {
        Status.TODO: "bold red",
        Status.EXPIRED: "red",
        Status.SUBMITTED: "yellow",
        Status.PEER: "magenta",
        Status.GRADED: "green",
        Status.DONE: "green",
    }.get(status, "dim")


def print_courses(courses: Iterable[Course], extra: dict[str, dict] | None = None) -> None:
    table = Table(box=None, header_style="bold")
    table.add_column("#", justify="right", style="dim")
    table.add_column("课程", max_width=40, overflow="ellipsis", no_wrap=True)
    table.add_column("教师", style="dim")
    table.add_column("状态")
    if extra:
        table.add_column("任务点")
        table.add_column("待交作业", justify="right")
        table.add_column("待考", justify="right")
    for idx, c in enumerate(courses, 1):
        row = [str(idx), c.name, c.teacher, "已结课" if c.is_retired else ("进行中" if c.is_started else "未开始")]
        if extra:
            info = extra.get(c.key, {})
            row += [
                str(info.get("jobs", "-")),
                str(info.get("todo_works", "-")),
                str(info.get("todo_exams", "-")),
            ]
        table.add_row(*row)
    console.print(table)


def print_tasks(
    tasks: Iterable[Task],
    *,
    show_course: bool = True,
    show_links: bool = False,
) -> None:
    table = Table(box=None, header_style="bold", pad_edge=False)
    table.add_column("类型", style="cyan", no_wrap=True, min_width=4)
    if show_course:
        table.add_column("课程", style="dim", no_wrap=True, min_width=12, max_width=20, overflow="ellipsis")
    table.add_column("标题", max_width=40, overflow="ellipsis", no_wrap=True)
    table.add_column("状态", no_wrap=True, min_width=6)
    table.add_column("剩余", justify="right", no_wrap=True, min_width=8)
    table.add_column("截止", no_wrap=True, min_width=16)
    if show_links:
        table.add_column("直达链接", style="blue", max_width=54, overflow="ellipsis", no_wrap=True)
    for t in tasks:
        row = [
            {"work": "作业", "exam": "考试", "chapter": "任务点"}[t.kind.value],
            *([t.course.name] if show_course else []),
            t.title,
            f"[{_status_style(t.status)}]{t.status_cn}[/]",
            _remaining(t.remaining),
            _dt(t.deadline),
        ]
        if show_links:
            row.append(t.url)
        table.add_row(*row)
    console.print(table)


def print_chapters(chapters: Iterable[Chapter], *, show_links: bool = False) -> None:
    table = Table(box=None, header_style="bold", pad_edge=False)
    table.add_column("章节", max_width=52, overflow="ellipsis", no_wrap=True)
    table.add_column("状态", no_wrap=True)
    table.add_column("进度", style="dim", no_wrap=True)
    if show_links:
        table.add_column("直达链接", style="blue", max_width=52, overflow="ellipsis", no_wrap=True)
    section = object()
    for ch in chapters:
        if ch.section != section:
            section = ch.section
            if section:
                table.add_row(f"[bold]{section}[/]", *([""] * (4 if show_links else 3)))
        mark = "✓" if ch.done else ("✗" if ch.done is False else "?")
        style = "green" if ch.done else ("red" if ch.done is False else "dim")
        indent = "  " * max(ch.level - 1, 0)
        row = [f"{indent}{ch.title}", f"[{style}]{mark}[/]", ch.progress]
        if show_links:
            row.append(ch.url)
        table.add_row(*row)
    console.print(table)


def print_files(files: Iterable[CourseFile]) -> None:
    table = Table(box=None, header_style="bold")
    table.add_column("名称", overflow="fold")
    table.add_column("大小", justify="right", no_wrap=True)
    table.add_column("上传者", style="dim", no_wrap=True)
    table.add_column("时间", style="dim", no_wrap=True)
    table.add_column("直链", style="blue", overflow="fold")
    for f in files:
        name = f"[bold]{f.name}[/]" if f.is_folder else f.name
        table.add_row(name, f.size, f.creator, f.created, f.url)
    console.print(table)


def print_notices(notices: Iterable[Notice]) -> None:
    for n in notices:
        flag = "" if n.read else "[bold red]●[/] "
        console.print(f"{flag}[dim]{n.time}[/]  [cyan]{n.sender}[/]  [bold]{n.title}[/]")
        if n.attachment_title:
            console.print(f"    [dim]附件：{n.attachment_title}[/]")
        if n.content:
            for line in n.content.splitlines()[:4]:
                console.print(f"    {line}")
        if n.url:
            console.print(f"    [blue]{n.url}[/]")
        console.print()


def print_stats(course: Course, stats: dict) -> None:
    from .stats import summary

    s = summary(stats)
    console.print(f"[bold]{course.name}[/]  [dim]{course.teacher}[/]")

    def line(label: str, value: Any, suffix: str = "") -> None:
        if value is None:
            return
        console.print(f"  {label:<8} {value}{suffix}")

    jobs = ""
    if s["job_done"] is not None and s["job_total"]:
        jobs = f"{s['job_done']}/{s['job_total']}（{s['job_rate']}%）"
    line("任务点", jobs)
    if s["job_rank"]:
        line("任务点排名", s["job_rank"], f" / {s['students']} 人")
    if s["work_total"]:
        line("作业", f"{s['work_done']}/{s['work_total']}（{s['work_rate']}%）", f"  得分 {s['work_score']}" if s["work_score"] not in (None, "*") else "")
    if s["test_total"]:
        avg = f"  平均 {s['test_avg']} 分" if s.get("test_avg") else ""
        line("章节测验", f"{s['test_done']}/{s['test_total']}{avg}")
    if s.get("study_count"):
        line("学习次数", s["study_count"])
    if s["all_sign"]:
        line("签到", f"出勤 {s['attendance']} / 共 {s['all_sign']}（{s['sign_rate']}%）",
             f"  缺勤 {s['absence']}  迟到 {s['late']}")
    console.print()
