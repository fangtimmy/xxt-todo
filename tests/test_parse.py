"""解析逻辑的回归测试。

fixtures/ 里是 2026-11-04 从真实账号抓下来的原始响应（已剔除无关脚本），
用来确保学习通改版时我们能第一时间发现。
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

from xxt import chapters, exams, files, parse, works
from xxt.models import Course, Status

FIXTURES = Path(__file__).parent / "fixtures"

C_LANG = Course("256516988", "156508442", "498981297", "C语言程序设计2025")
AI = Course("255826831", "131118343", "498981297", "人工智能+教育创新")


def load(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8", errors="ignore")


# ---------------------------------------------------------------- 作业


def test_worklist_fixture():
    tasks = works.parse(load("worklist.html"), C_LANG)
    assert len(tasks) == 7
    titles = {t.title for t in tasks}
    assert "实验2" in titles
    assert all(t.kind.value == "work" for t in tasks)
    assert all(t.ref.isdigit() for t in tasks)
    # 每条都必须能拼出直达链接
    assert all(t.url.startswith("https://mooc1-api.chaoxing.com/work/phone/task-work?") for t in tasks)

    submitted = [t for t in tasks if t.title == "实验2"][0]
    assert submitted.status is Status.SUBMITTED
    graded = [t for t in tasks if t.title == "作业5"][0]
    assert graded.status is Status.GRADED
    assert graded.score.replace(".", "").isdigit()  # 已完成会带分数


def test_work_status_codes():
    html = """
    <dl>
      <dt data="/work/phone/task-work?taskrefId=11&enc_task=a" status="1">
        <div class="fl workLeft"><h3>没交</h3><p>2026-11-01</p></div>
        <span class="fr workRight">未交</span>
      </dt>
      <dt data="/work/phone/task-work?taskrefId=12&enc_task=b" status="2">
        <div class="fl workLeft"><h3>过期</h3><p>2026-10-01</p></div>
        <span class="fr workRight">未交</span>
      </dt>
      <dt data="/work/phone/task-work?taskrefId=13&enc_task=c" status="3">
        <div class="fl workLeft"><h3>等批</h3><p>2026-10-02</p></div>
        <span class="fr workRight">待批阅</span>
      </dt>
      <dt data="/work/phone/task-work?taskrefId=14&enc_task=d" status="4">
        <div class="fl workLeft"><h3>好了</h3><p>2026-10-03</p></div>
        <span class="fr workRight">已完成</span>
      </dt>
    </dl>
    """
    tasks = {t.title: t for t in works.parse(html, C_LANG)}
    assert tasks["没交"].status is Status.TODO
    assert tasks["过期"].status is Status.EXPIRED
    assert tasks["等批"].status is Status.SUBMITTED
    assert tasks["好了"].status is Status.GRADED


def test_work_status_fallback_without_code():
    html = """
    <dt data="/work/phone/task-work?taskrefId=1">
      <h3>繁体互评</h3><span>待互評</span>
    </dt>
    """
    tasks = works.parse(html, C_LANG)
    assert tasks[0].status is Status.PEER


# ---------------------------------------------------------------- 考试


def test_examlist_fixture():
    tasks = exams.parse(load("examlist.html"), C_LANG)
    assert tasks == [] or all(t.kind.value == "exam" for t in tasks)


def test_exam_parsing():
    html = """
    <table>
      <tr data="/exam/phone/task-exam?taskrefId=8808904&courseId=1&classId=2&from=examlist"
          title="期末考试-教育技术学" status="4">
        <td class="ltd texthidden">期末考试-教育技术学</td>
        <td align="center">---</td>
        <td align="center" class="green">完成</td>
        <td class="rtd"><span class="go"></span></td>
      </tr>
      <tr data="/exam/phone/task-exam?taskrefId=9&courseId=1&classId=2&from=examlist"
          title="期中考试" status="1">
        <td>期中考试</td><td>78.5</td><td>未交</td><td></td>
      </tr>
    </table>
    """
    tasks = {t.title: t for t in exams.parse(html, AI)}
    assert tasks["期末考试-教育技术学"].status is Status.GRADED
    assert tasks["期末考试-教育技术学"].score == ""     # "---" 不是分数
    assert tasks["期中考试"].status is Status.TODO
    assert "from=examlist" in tasks["期中考试"].url


# ---------------------------------------------------------------- 章节


def test_chapters_fixture():
    chs, meta = chapters.parse(load("studentcourse.html"), AI)
    assert len(chs) == 79
    assert all(ch.done is True for ch in chs)
    assert len(meta["stuenc"]) == 32
    assert chs[0].section == "绪论"
    assert chs[0].url.startswith("https://mooc1.chaoxing.com/mycourse/studentstudy?")
    assert f"enc={meta['stuenc']}" in chs[0].url


def test_chapter_without_job_points_is_unknown():
    html = """
    <div class="chapter_unit">
      <div class="chapter_item">
        <div class="catalog_name"><a class="clicktitle">第一单元</a></div>
      </div>
      <div class="catalog_level"><ul><li>
        <div class="chapter_item" id="cur860104006" title="第一课时">
          <div class="catalog_name"><a class="clicktitle"><span class="catalog_sbar">1.1</span> 第一课时</a></div>
          <div class="catalog_task">
            <div class="catalog_jindu catalog_tishi120"><span class="catalog_points_yi">0</span></div>
          </div>
        </div>
      </li></ul></div>
    </div>
    """
    chs, _ = chapters.parse(html, C_LANG, has_job_points=False)
    assert chs[0].done is None

    chs, _ = chapters.parse(html, C_LANG, has_job_points=True)
    assert chs[0].done is False


# ---------------------------------------------------------------- 资料


def test_files_fixture():
    rows = files.parse(load("datalist.html"), AI)
    assert len(rows) == 2
    folder = [r for r in rows if r.is_folder][0]
    assert folder.url == ""
    doc = [r for r in rows if not r.is_folder][0]
    assert doc.name.endswith(".docx")
    assert doc.size == "14KB"
    assert doc.creator == "薛松"
    assert "downloadData?dataId=1229224064" in doc.url


# ---------------------------------------------------------------- 小工具


def test_duration_parsing():
    assert parse.duration_seconds("剩余20小时26分钟") == 20 * 3600 + 26 * 60
    assert parse.duration_seconds("剩余1天3小时") == 86400 + 3 * 3600
    assert parse.duration_seconds("剩余45分钟") == 45 * 60
    assert parse.duration_seconds("") is None
    assert parse.duration_seconds("没有数字") is None


def test_deadline_from_now():
    now = datetime(2026, 11, 4, 12, 0)
    assert parse.deadline_from("剩余2小时", now) == datetime(2026, 11, 4, 14, 0)


def test_parse_datetime_formats():
    assert parse.parse_datetime("2025-12-16") == datetime(2025, 12, 16)
    assert parse.parse_datetime("2026-11-04 12:32") == datetime(2026, 11, 4, 12, 32)
    assert parse.parse_datetime("垃圾") is None
