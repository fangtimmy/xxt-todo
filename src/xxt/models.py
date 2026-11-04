"""数据结构。"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum


class Kind(str, Enum):
    WORK = "work"
    EXAM = "exam"
    CHAPTER = "chapter"


class Status(str, Enum):
    TODO = "todo"
    SUBMITTED = "submitted"
    PEER = "peer"
    GRADED = "graded"
    EXPIRED = "expired"
    DONE = "done"
    UNKNOWN = "unknown"


STATUS_CN: dict[Status, str] = {
    Status.TODO: "未交",
    Status.SUBMITTED: "待批阅",
    Status.PEER: "待互评",
    Status.GRADED: "已批阅",
    Status.EXPIRED: "已过期",
    Status.DONE: "已完成",
    Status.UNKNOWN: "未知",
}

KIND_CN = {Kind.WORK: "作业", Kind.EXAM: "考试", Kind.CHAPTER: "任务点"}


@dataclass
class Course:
    course_id: str
    class_id: str
    cpi: str
    name: str
    teacher: str = ""
    is_retired: bool = False
    is_started: bool = True
    end_date: str = ""

    @property
    def key(self) -> str:
        return f"{self.course_id}_{self.class_id}"

    def __str__(self) -> str:  # pragma: no cover - 便于调试
        return f"{self.name}（{self.course_id}/{self.class_id}）"


@dataclass
class Task:
    kind: Kind
    course: Course
    title: str
    status: Status
    status_text: str = ""
    ref: str = ""
    deadline: datetime | None = None
    remaining: int | None = None  # 秒
    score: str = ""
    published: datetime | None = None
    url: str = ""
    extra: dict = field(default_factory=dict)

    @property
    def actionable(self) -> bool:
        """还没交、且还能交（已过期的单独归类）。"""
        return self.status == Status.TODO

    @property
    def status_cn(self) -> str:
        return STATUS_CN.get(self.status, "未知")


@dataclass
class Chapter:
    course: Course
    knowledge_id: str
    title: str
    section: str = ""
    level: int = 0
    done: bool | None = None
    progress: str = ""
    url: str = ""

    @property
    def unfinished(self) -> bool:
        return self.done is False


@dataclass
class CourseFile:
    course: Course
    name: str
    kind: str = ""
    data_id: str = ""
    is_folder: bool = False
    size: str = ""
    creator: str = ""
    created: str = ""
    url: str = ""


@dataclass
class Notice:
    title: str
    content: str = ""
    time: str = ""
    sender: str = ""
    read: bool = True
    url: str = ""
    folder: str = ""
    attachment_title: str = ""
