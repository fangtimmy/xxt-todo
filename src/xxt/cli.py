"""命令行入口。"""

from __future__ import annotations

import argparse
import re
import sys
import webbrowser
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta

from . import chapters as chapters_mod
from . import context as context_mod
from . import courses as courses_mod
from . import exams as exams_mod
from . import files as files_mod
from . import inbox as inbox_mod
from . import render
from . import stats as stats_mod
from . import works as works_mod
from .client import AuthError, Client, XxtError
from .config import CONCURRENCY
from .models import Kind, Status, Task

KIND_ORDER = {Kind.WORK: 0, Kind.EXAM: 1, Kind.CHAPTER: 2}


# ---------------------------------------------------------------- 帮助函数


def _parse_window(text: str | None) -> timedelta | None:
    if not text or text in {"all", "0"}:
        return None
    m = re.fullmatch(r"(\d+)([dhm])", text.strip().lower())
    if not m:
        raise SystemExit(f"看不懂的时间窗口：{text}（示例：7d / 36h / 90m）")
    value, unit = int(m.group(1)), m.group(2)
    return timedelta(days=value) if unit == "d" else timedelta(hours=value) if unit == "h" else timedelta(minutes=value)


def _load_courses(client: Client, args) -> list:
    all_courses = courses_mod.fetch(client)
    if getattr(args, "active", False):
        all_courses = [c for c in all_courses if not c.is_retired]
    return all_courses


def _pick(client: Client, args, *, required: bool = False) -> list:
    all_courses = _load_courses(client, args)
    if not all_courses:
        raise SystemExit("没有读到任何课程")
    selector = getattr(args, "course", None)
    if selector is None:
        if required:
            raise SystemExit("请指定课程（序号或名字片段），先跑 xxt courses 看看")
        return all_courses
    picked = courses_mod.resolve(all_courses, selector)
    if not picked:
        names = "\n".join(f"  {i}. {c.name}" for i, c in enumerate(all_courses, 1))
        raise SystemExit(f"没匹配到课程「{selector}」，可选：\n{names}")
    return picked


def _gather(client: Client, course, *, with_job: bool = True) -> dict:
    """并发地抓一门课的四类数据。"""
    result = {"course": course, "works": [], "exams": [], "chapters": [], "job": None, "errors": []}
    try:
        result["works"] = works_mod.fetch(client, course)
    except XxtError as exc:
        result["errors"].append(f"作业：{exc}")
    try:
        result["exams"] = exams_mod.fetch(client, course)
    except XxtError as exc:
        result["errors"].append(f"考试：{exc}")

    has_jobs: bool | None = None
    if with_job:
        try:
            job_stats = stats_mod.fetch(client, course, only=("job",))
            result["job"] = stats_mod.summary(job_stats)
            has_jobs = stats_mod.has_job_points(job_stats)
        except XxtError as exc:
            result["errors"].append(f"统计：{exc}")

    try:
        chs, meta = chapters_mod.fetch(client, course, has_job_points=has_jobs)
        result["chapters"] = chs
        result["context"] = meta
    except XxtError as exc:
        result["errors"].append(f"章节：{exc}")
    return result


def _gather_all(client: Client, course_list, *, with_job: bool = True) -> list[dict]:
    with ThreadPoolExecutor(max_workers=max(1, CONCURRENCY)) as pool:
        return list(pool.map(lambda c: _gather(client, c, with_job=with_job), course_list))


def _fill_deadlines(client: Client, gathered: list[dict]) -> None:
    """给「未交/待批阅」的作业补截止时间（需要 workEnc，走桌面版列表）。"""
    def work(item: dict) -> None:
        course = item["course"]
        pending = [t for t in item["works"] if t.status in (Status.TODO, Status.SUBMITTED)]
        if not pending:
            return
        try:
            ctx = context_mod.fetch(client, course)
            works_mod.enrich_deadlines(client, course, item["works"], ctx.get("workEnc", ""))
        except XxtError as exc:
            item["errors"].append(f"截止时间：{exc}")

    with ThreadPoolExecutor(max_workers=max(1, CONCURRENCY)) as pool:
        list(pool.map(work, gathered))


def _tasks_from(gathered: list[dict], *, include_expired: bool = False) -> list[Task]:
    tasks: list[Task] = []
    for item in gathered:
        for t in item["works"]:
            if t.status == Status.TODO or (include_expired and t.status == Status.EXPIRED):
                tasks.append(t)
        for t in item["exams"]:
            if t.status in (Status.TODO, Status.UNKNOWN) or (include_expired and t.status == Status.EXPIRED):
                tasks.append(t)
        for ch in item["chapters"]:
            if ch.done is False:
                tasks.append(
                    Task(
                        kind=Kind.CHAPTER,
                        course=ch.course,
                        title=f"{ch.section} / {ch.title}" if ch.section else ch.title,
                        status=Status.TODO,
                        status_text=ch.progress,
                        ref=ch.knowledge_id,
                        url=ch.url,
                    )
                )
    return tasks


def _sort_tasks(tasks: list[Task]) -> list[Task]:
    def key(t: Task):
        return (
            t.deadline is None,
            t.deadline or datetime.max,
            KIND_ORDER.get(t.kind, 9),
            t.course.name,
            t.title,
        )

    return sorted(tasks, key=key)


# ---------------------------------------------------------------- 子命令


def cmd_courses(client: Client, args) -> int:
    course_list = _load_courses(client, args)
    extra = None
    if args.stats:
        gathered = _gather_all(client, course_list, with_job=True)
        extra = {}
        for item in gathered:
            jobs = "-"
            job = item.get("job") or {}
            if job.get("job_total"):
                jobs = f"{job.get('job_done')}/{job.get('job_total')}"
            extra[item["course"].key] = {
                "jobs": jobs,
                "todo_works": len([t for t in item["works"] if t.status == Status.TODO]),
                "todo_exams": len([t for t in item["exams"] if t.status in (Status.TODO, Status.UNKNOWN)]),
            }
    if extra:
        for item in gathered:
            for msg in item["errors"]:
                render.err_console.print(f"[yellow]! {item['course'].name} {msg}[/]")
    if args.json:
        payload = [render.course_dict(c) for c in course_list]
        if extra:
            for row in payload:
                key = f"{row['course_id']}_{row['class_id']}"
                row.update(extra.get(key, {}))
        render.dump_json(payload)
        return 0
    render.print_courses(course_list, extra)
    return 0


def cmd_todo(client: Client, args) -> int:
    window = _parse_window(args.window)
    course_list = _pick(client, args)
    gathered = _gather_all(client, course_list, with_job=True)
    _fill_deadlines(client, gathered)

    for item in gathered:
        for msg in item["errors"]:
            render.err_console.print(f"[yellow]! {item['course'].name} {msg}[/]")

    tasks = _tasks_from(gathered, include_expired=args.expired)
    if window is not None:
        now = datetime.now()
        limit = now + window
        tasks = [t for t in tasks if t.deadline is None or t.deadline <= limit]
    tasks = _sort_tasks(tasks)

    if args.json:
        render.dump_json([render.task_dict(t) for t in tasks])
        return 0
    if not tasks:
        render.console.print("[green]没有待办，收工。[/]")
        return 0

    render.print_tasks(tasks, show_links=args.links)
    expired = len([t for t in tasks if t.status == Status.EXPIRED])
    render.console.print(
        f"\n共 [bold]{len(tasks)}[/] 项待办"
        + (f"，其中 [red]{expired}[/] 项已过期" if expired else "")
    )
    if args.open:
        for t in tasks[:10]:
            if t.url:
                webbrowser.open(t.url)
    return 0


def cmd_chapters(client: Client, args) -> int:
    course_list = _pick(client, args, required=True)
    rows = []
    for course in course_list:
        stats = None
        try:
            job_stats = stats_mod.fetch(client, course, only=("job",))
            stats = stats_mod.has_job_points(job_stats)
        except XxtError:
            stats = None
        chs, meta = chapters_mod.fetch(client, course, has_job_points=stats)
        rows.append((course, chs, meta))

    if args.json:
        payload = []
        for course, chs, _meta in rows:
            payload.extend(render.chapter_dict(ch) for ch in chs if not args.unfinished or ch.unfinished)
        render.dump_json(payload)
        return 0

    for course, chs, meta in rows:
        done = len([c for c in chs if c.done])
        show = [c for c in chs if not args.unfinished or c.unfinished]
        render.console.print(
            f"[bold]{course.name}[/]  [dim]{course.teacher}[/]  "
            f"章节点 {done}/{len(chs)}" + (f"  页面口径 {meta['progress_text']}" if meta.get("progress_text") else "")
        )
        if not show:
            render.console.print("  [green]没有未完成的章节[/]\n")
            continue
        render.print_chapters(show, show_links=args.links)
        render.console.print()
    return 0


def cmd_works(client: Client, args) -> int:
    course_list = _pick(client, args)
    wanted: set[Status] | None = None
    if args.status:
        wanted = {Status(s) for s in args.status}

    gathered = _gather_all(client, course_list, with_job=False)
    _fill_deadlines(client, gathered)
    tasks = [t for item in gathered for t in item["works"]]
    if wanted:
        tasks = [t for t in tasks if t.status in wanted]
    tasks = _sort_tasks(tasks)

    if args.json:
        render.dump_json([render.task_dict(t) for t in tasks])
        return 0
    render.print_tasks(tasks, show_links=args.links)
    return 0


def cmd_exams(client: Client, args) -> int:
    course_list = _pick(client, args)
    gathered = _gather_all(client, course_list, with_job=False)
    tasks = [t for item in gathered for t in item["exams"]]
    if args.status:
        wanted = {Status(s) for s in args.status}
        tasks = [t for t in tasks if t.status in wanted]
    tasks = _sort_tasks(tasks)

    if args.json:
        render.dump_json([render.task_dict(t) for t in tasks])
        return 0
    render.print_tasks(tasks, show_links=args.links)
    return 0


def cmd_stats(client: Client, args) -> int:
    course_list = _pick(client, args)
    payload = []
    for course in course_list:
        try:
            stats = stats_mod.fetch(client, course)
        except XxtError as exc:
            render.err_console.print(f"[yellow]! {course.name}：{exc}[/]")
            continue
        payload.append({"course": render.course_dict(course), "summary": stats_mod.summary(stats)})
        if not args.json:
            render.print_stats(course, stats)
    if args.json:
        render.dump_json(payload)
    return 0


def cmd_files(client: Client, args) -> int:
    course_list = _pick(client, args)
    rows = []
    for course in course_list:
        try:
            rows.extend(files_mod.fetch(client, course))
        except XxtError as exc:
            render.err_console.print(f"[yellow]! {course.name}：{exc}[/]")
    if args.json:
        render.dump_json([render.file_dict(f) for f in rows])
        return 0
    if not rows:
        render.console.print("[dim]没有资料[/]")
        return 0
    render.print_files(rows)
    return 0


def cmd_inbox(client: Client, args) -> int:
    notices = inbox_mod.fetch(client, box=args.box, limit=args.limit)
    if args.json:
        render.dump_json([render.notice_dict(n) for n in notices])
        return 0
    if not notices:
        render.console.print("[dim]收件箱是空的[/]")
        return 0
    render.print_notices(notices)
    return 0


def cmd_search(client: Client, args) -> int:
    keyword = args.keyword.strip()
    if not keyword:
        raise SystemExit("给个关键词")
    course_list = _pick(client, args)
    gathered = _gather_all(client, course_list, with_job=False)
    hits: list[Task] = []
    for item in gathered:
        for t in item["works"] + item["exams"]:
            if keyword in t.title:
                hits.append(t)
        for ch in item["chapters"]:
            if keyword in ch.title:
                hits.append(
                    Task(
                        kind=Kind.CHAPTER,
                        course=ch.course,
                        title=f"{ch.section} / {ch.title}" if ch.section else ch.title,
                        status=Status.DONE if ch.done else (Status.TODO if ch.done is False else Status.UNKNOWN),
                        ref=ch.knowledge_id,
                        url=ch.url,
                    )
                )
    hits = _sort_tasks(hits)
    if args.json:
        render.dump_json([render.task_dict(t) for t in hits])
        return 0
    if not hits:
        render.console.print("[dim]没搜到[/]")
        return 0
    render.print_tasks(hits, show_links=args.links)
    return 0


def cmd_doctor(client: Client, args) -> int:
    """体检：cookie 对各个子系统是否还有效。"""
    rows: list[tuple[str, bool, str]] = []
    course_list = []
    try:
        course_list = courses_mod.fetch(client)
        rows.append(("课程列表", True, f"{len(course_list)} 门课程"))
    except XxtError as exc:
        rows.append(("课程列表", False, str(exc)))

    try:
        notices = inbox_mod.fetch(client, limit=1)
        rows.append(("收件箱", True, f"最新 {len(notices)} 条"))
    except XxtError as exc:
        rows.append(("收件箱", False, str(exc)))

    live = [c for c in course_list if not c.is_retired] or course_list
    if live:
        course = live[0]
        for label, fn in (
            ("作业接口", lambda: f"{len(works_mod.fetch(client, course))} 条"),
            ("考试接口", lambda: f"{len(exams_mod.fetch(client, course))} 条"),
            ("章节接口", lambda: f"{len(chapters_mod.fetch(client, course)[0])} 个节点"),
            ("统计接口", lambda: "可读" if stats_mod.fetch(client, course, only=("job",)) else "空"),
            ("资料接口", lambda: f"{len(files_mod.fetch(client, course))} 个文件"),
        ):
            try:
                rows.append((label, True, fn()))
            except XxtError as exc:
                rows.append((label, False, str(exc)))

    render.console.print(f"cookie 文件：[bold]{client.cookie_file}[/]\n")
    for label, ok, detail in rows:
        mark = "[green]✓[/]" if ok else "[red]✗[/]"
        render.console.print(f"  {mark} {label:<10} {detail}")
    return 0 if all(ok for _, ok, _ in rows) else 1


# ---------------------------------------------------------------- 参数


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="xxt",
        description="学习通（超星）只读查询工具：作业 / 考试 / 章节任务点 / 学习统计 / 资料 / 收件箱",
    )
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--cookie", help="cookie 文件路径（默认 ~/.config/xxt/cookies.txt）")
    common.add_argument("--json", action="store_true", help="输出 JSON")
    common.add_argument("--active", action="store_true", help="只看未结课课程")

    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("courses", parents=[common], help="课程清单")
    p.add_argument("--stats", action="store_true", help="附带任务点/待办数量（较慢）")
    p.set_defaults(func=cmd_courses)

    p = sub.add_parser("todo", parents=[common], help="跨课程待办：作业 + 考试 + 未完成任务点")
    p.add_argument("--course", help="只看某门课（序号或名字片段）")
    p.add_argument("--window", default="all", help="只看多久内到期：7d / 36h / all（默认 all）")
    p.add_argument("--expired", action="store_true", help="把已过期的也列出来")
    p.add_argument("--open", action="store_true", help="用浏览器打开前 10 条")
    p.add_argument("--links", action="store_true", help="显示每条待办的直达链接")
    p.set_defaults(func=cmd_todo)

    p = sub.add_parser("chapters", parents=[common], help="章节树与任务点完成情况")
    p.add_argument("course", nargs="?", help="课程序号或名字片段")
    p.add_argument("--unfinished", action="store_true", help="只列未完成")
    p.add_argument("--links", action="store_true", help="显示章节点直达链接")
    p.set_defaults(func=cmd_chapters, course=None)

    p = sub.add_parser("works", parents=[common], help="作业清单")
    p.add_argument("course", nargs="?", help="课程序号或名字片段")
    p.add_argument("--status", nargs="+", type=str.lower, choices=[s.value for s in Status], help="按状态过滤")
    p.add_argument("--links", action="store_true", help="显示直达链接")
    p.set_defaults(func=cmd_works)

    p = sub.add_parser("exams", parents=[common], help="考试清单")
    p.add_argument("course", nargs="?", help="课程序号或名字片段")
    p.add_argument("--status", nargs="+", type=str.lower, choices=[s.value for s in Status], help="按状态过滤")
    p.add_argument("--links", action="store_true", help="显示直达链接")
    p.set_defaults(func=cmd_exams)

    p = sub.add_parser("stats", parents=[common], help="课程学习统计（任务点/排名/签到/作业）")
    p.add_argument("course", nargs="?", help="课程序号或名字片段")
    p.set_defaults(func=cmd_stats)

    p = sub.add_parser("files", parents=[common], help="课程资料清单（只输出直链）")
    p.add_argument("course", nargs="?", help="课程序号或名字片段")
    p.set_defaults(func=cmd_files)

    p = sub.add_parser("inbox", parents=[common], help="收件箱")
    p.add_argument("--box", choices=["received", "sent"], default="received")
    p.add_argument("--limit", type=int, default=20)
    p.set_defaults(func=cmd_inbox)

    p = sub.add_parser("doctor", parents=[common], help="体检：cookie 对各接口是否有效")
    p.set_defaults(func=cmd_doctor)

    p = sub.add_parser("search", parents=[common], help="跨课程按标题搜索")
    p.add_argument("keyword")
    p.add_argument("--course", help="限定课程（序号或名字片段）")
    p.add_argument("--links", action="store_true", help="显示直达链接")
    p.set_defaults(func=cmd_search)

    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        with Client(cookie_file=args.cookie or None) as client:
            return args.func(client, args)
    except AuthError as exc:
        render.err_console.print(f"[bold red]登录态不可用：[/]{exc}")
        render.err_console.print(
            "[dim]提示：用 Playwright 登录 i.chaoxing.com 后导出 Netscape 格式 cookies 到 "
            "~/.config/xxt/cookies.txt，或用 XXT_COOKIE_FILE 指定路径。[/]"
        )
        return 2
    except XxtError as exc:
        render.err_console.print(f"[bold red]出错了：[/]{exc}")
        return 1
    except KeyboardInterrupt:
        return 130


if __name__ == "__main__":
    sys.exit(main())
