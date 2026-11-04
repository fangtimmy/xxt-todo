"""所有直达链接的唯一构造处。

学习通的 URL 参数含义靠逆向，散落各处很容易写错，集中放在这里。
"""

from __future__ import annotations

from urllib.parse import urlencode

from .models import Course

MOOC1 = "https://mooc1.chaoxing.com"
MOOC1_API = "https://mooc1-api.chaoxing.com"
MOOC2_ANS = "https://mooc2-ans.chaoxing.com"
STAT2 = "https://stat2-ans.chaoxing.com"
NOTICE = "https://notice.chaoxing.com"
MOBILELEARN = "https://mobilelearn.chaoxing.com"


def _q(base: str, params: dict | None = None, **kw) -> str:
    merged: dict = dict(params or {})
    merged.update(kw)
    clean = {k: v for k, v in merged.items() if v not in (None, "")}
    return f"{base}?{urlencode(clean)}"


def course_home(c: Course) -> str:
    """课程首页（章节 + 侧边栏）。"""
    return _q(
        f"{MOOC2_ANS}/mooc2-ans/mycourse/studentcourse",
        courseid=c.course_id,
        clazzid=c.class_id,
        cpi=c.cpi,
        ut="s",
    )


def chapter(c: Course, knowledge_id: str, stuenc: str = "") -> str:
    """章节点直达（学习页）。stuenc 取自课程页面里的 `var enc`。"""
    return _q(
        f"{MOOC1}/mycourse/studentstudy",
        chapterId=knowledge_id,
        courseId=c.course_id,
        clazzid=c.class_id,
        cpi=c.cpi,
        enc=stuenc,
        mooc2=1,
        hidetype=0,
        fanyaVersion=0,
    )


def work(c: Course, taskref_id: str, enc_task: str = "") -> str:
    """作业直达（手机版，浏览器会自动跳到答题页 / 作业报告）。"""
    return _q(
        f"{MOOC1_API}/work/phone/task-work",
        taskrefId=taskref_id,
        courseId=c.course_id,
        classId=c.class_id,
        enc_task=enc_task,
    )


def exam(c: Course, taskref_id: str, enc_task: str = "") -> str:
    """考试直达（手机版）。"""
    return _q(
        f"{MOOC1_API}/exam/phone/task-exam",
        taskrefId=taskref_id,
        courseId=c.course_id,
        classId=c.class_id,
        **{"from": "examlist", "enc_task": enc_task},
    )


def work_list(c: Course, work_enc: str = "", page: int = 1) -> str:
    """桌面版作业列表页（带剩余时间，需要 workEnc）。"""
    return _q(
        f"{MOOC1}/mooc-ans/mooc2/work/list",
        courseId=c.course_id,
        classId=c.class_id,
        cpi=c.cpi,
        enc=work_enc,
        pageNum=page,
    )


def exam_list(c: Course, stuenc: str = "", exam_enc: str = "", openc: str = "") -> str:
    """桌面版考试列表页（注意是 exam-ans 前缀 + 小写 courseid）。"""
    return _q(
        f"{MOOC1}/exam-ans/mooc2/exam/exam-list",
        courseid=c.course_id,
        clazzid=c.class_id,
        cpi=c.cpi,
        ut="s",
        stuenc=stuenc,
        enc=exam_enc,
        openc=openc,
    )


def download(c: Course, data_id: str) -> str:
    """课程资料下载直链。"""
    return _q(
        f"{MOOC1}/coursedata/downloadData",
        dataId=data_id,
        classId=c.class_id,
        cpi=c.cpi,
        courseId=c.course_id,
        ut="s",
    )


def files_page(c: Course) -> str:
    return _q(
        f"{MOOC2_ANS}/mooc2-ans/coursedata/stu-datalist",
        courseid=c.course_id,
        clazzid=c.class_id,
        cpi=c.cpi,
        ut="s",
    )


def stats_page(c: Course) -> str:
    return _q(
        f"{STAT2}/study-data/index",
        courseid=c.course_id,
        clazzid=c.class_id,
        cpi=c.cpi,
        ut="s",
    )
