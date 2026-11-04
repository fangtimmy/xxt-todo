"""课程资料清单（只输出直链，不下载）。"""

from __future__ import annotations

from urllib.parse import unquote

from selectolax.lexbor import LexborHTMLParser as HTMLParser

from . import links
from . import parse as pu
from .client import Client
from .models import Course, CourseFile


def _cell(node, cls: str) -> str:
    found = node.css_first(f"li.{cls}")
    return pu.squash(found.text()) if found else ""


def fetch(client: Client, course: Course) -> list[CourseFile]:
    html = client.get_text(links.files_page(course), referer=links.course_home(course))
    return parse(html, course)


def parse(html: str, course: Course) -> list[CourseFile]:
    tree = HTMLParser(html)
    files: list[CourseFile] = []

    for node in tree.css("ul.dataBody_td"):
        attrs = node.attributes
        data_id = (attrs.get("id") or "").strip()
        kind = (attrs.get("type") or "").strip()
        name = unquote(attrs.get("dataname") or "").strip()
        if not name:
            link = node.css_first("li.dataBody_name_stu a")
            if link is not None:
                name = pu.squash(link.attributes.get("title") or link.text())
        if not name or not data_id:
            continue

        is_folder = kind == "afolder"
        size = "" if is_folder else _cell(node, "dataBody_size_stu")
        creator = "" if is_folder else _cell(node, "dataBody_creater_stu")
        created = "" if is_folder else _cell(node, "dataBody_time_stu")

        files.append(
            CourseFile(
                course=course,
                name=name,
                kind=kind,
                data_id=data_id,
                is_folder=is_folder,
                size="" if size == "-" else size,
                creator="" if creator == "-" else creator,
                created="" if created == "-" else created,
                url="" if is_folder else links.download(course, data_id),
            )
        )
    return files
