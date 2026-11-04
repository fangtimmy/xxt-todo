"""课程学习统计（stat2 的 JSON 接口）。

先 GET 一次 study-data/index 拿到 pEnc，再打下面这些接口。
"""

from __future__ import annotations

from . import links
from .client import Client, XxtError
from .models import Course

API = f"{links.STAT2}/stat2/study-data"

GET_ENDPOINTS = ("job", "work", "test", "score", "weekPv")


def _penc(html: str) -> str:
    import re

    m = re.search(r"id=[\"']pEnc[\"'][^>]*value=[\"']([^\"']+)", html)
    if not m:
        m = re.search(r"value=[\"']([0-9a-f]{32})[\"'][^>]*id=[\"']pEnc", html)
    return m.group(1) if m else ""


def fetch(client: Client, course: Course, *, only: tuple[str, ...] | None = None) -> dict:
    html = client.get_text(
        f"{links.STAT2}/study-data/index",
        params={"courseid": course.course_id, "clazzid": course.class_id, "cpi": course.cpi, "ut": "s"},
    )
    penc = _penc(html)
    if not penc:
        raise XxtError(f"没取到 pEnc，学习记录页可能改版了：{course.name}")

    base = {
        "clazzid": course.class_id,
        "courseid": course.course_id,
        "cpi": course.cpi,
        "ut": "s",
        "pEnc": penc,
    }
    names = only or GET_ENDPOINTS
    out: dict = {"pEnc": penc}
    for name in names:
        try:
            out[name] = client.get_json(f"{API}/{name}", params=base, referer=links.stats_page(course))
        except XxtError as exc:
            out[name] = {"error": str(exc)}

    if only is None or "sign" in only:
        try:
            out["sign"] = client.post_form(
                f"{API}/sign",
                data={**base, "semesterName": "", "mixtureType": "0"},
                referer=links.stats_page(course),
            )
        except XxtError as exc:
            out["sign"] = {"error": str(exc)}
    return out


def summary(stats: dict) -> dict:
    """把 stat2 返回的一堆 JSON 汇总成一行人类可读的数字。"""
    job = (stats.get("job") or {}).get("data") or {}
    work = (stats.get("work") or {}).get("data") or {}
    test = (stats.get("test") or {}).get("data") or {}
    sign = stats.get("sign") or {}
    if "error" in stats.get("job", {}):
        job = {}
    return {
        "job_done": job.get("job"),
        "job_total": job.get("publishJobNum"),
        "job_rate": job.get("jobFinishRate"),
        "job_rank": job.get("jobRank"),
        "students": job.get("studentCount"),
        "work_done": work.get("finishCount"),
        "work_total": work.get("receivedNum"),
        "work_rate": work.get("finishPer"),
        "work_score": work.get("workScore"),
        "test_done": (test or {}).get("jobCount"),
        "test_total": (test or {}).get("totalJob"),
        "test_avg": (test or {}).get("testAvgScore"),
        "study_count": sum(((stats.get("weekPv") or {}).get("data") or {}).get("counts") or []),
        "attendance": sign.get("attendanceCount"),
        "absence": sign.get("absenceCount"),
        "late": sign.get("lateCount"),
        "leave": sign.get("leaveCount"),
        "sign_rate": sign.get("signPer"),
        "all_sign": sign.get("allCount"),
    }


def has_job_points(stats: dict) -> bool | None:
    job = (stats.get("job") or {}).get("data") or {}
    total = job.get("publishJobNum")
    if total is None:
        return None
    return bool(int(total))
