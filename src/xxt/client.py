"""HTTP 客户端：cookie 载入、限速、重试、登录态判定。"""

from __future__ import annotations

import http.cookiejar
import os
import re
import threading
import time
from pathlib import Path
from typing import Any

import httpx

from . import config


class XxtError(RuntimeError):
    """通用错误。"""


class AuthError(XxtError):
    """cookie 缺失或已失效。"""


def _load_netscape(path: Path) -> list[tuple[str, str, str, str]]:
    jar = http.cookiejar.MozillaCookieJar(str(path))
    jar.load(ignore_discard=True, ignore_expires=True)
    return [(c.name, c.value, c.domain, c.path or "/") for c in jar]


def _load_plain(text: str) -> list[tuple[str, str, str, str]]:
    """解析浏览器里直接复制出来的 `k=v; k=v` 串。"""
    pairs: list[tuple[str, str, str, str]] = []
    for chunk in re.split(r"[;\n]", text):
        chunk = chunk.strip()
        if not chunk or "=" not in chunk:
            continue
        name, _, value = chunk.partition("=")
        name = name.strip()
        if name in {"Path", "Domain", "Expires", "HttpOnly", "Secure", "SameSite"}:
            continue
        pairs.append((name, value.strip(), ".chaoxing.com", "/"))
    return pairs


def _referer(value: str | None) -> dict:
    """stat2 / notice 这类接口会校验 Referer，缺了直接 403。"""
    return {"Referer": value} if value else {}


class Client:
    def __init__(
        self,
        cookie_file: Path | None = None,
        *,
        timeout: float | None = None,
        min_interval: float | None = None,
    ) -> None:
        self.cookie_file = Path(cookie_file or config.COOKIE_FILE)
        self._lock = threading.Lock()
        self._last = 0.0
        self.min_interval = config.MIN_INTERVAL if min_interval is None else min_interval
        # 学习通是境内站点，默认忽略环境变量里的代理（HTTPS_PROXY 常指向 socks，
        # httpx 不认 socks:// 这个 scheme，会直接抛错）。需要走代理时设 XXT_TRUST_ENV=1。
        self.http = httpx.Client(
            timeout=config.TIMEOUT if timeout is None else timeout,
            follow_redirects=True,
            trust_env=os.environ.get("XXT_TRUST_ENV") == "1",
            headers={
                "User-Agent": config.USER_AGENT,
                "Accept": "text/html,application/xhtml+xml,application/json;q=0.9,*/*;q=0.8",
                "Accept-Language": "zh-CN,zh;q=0.9",
            },
        )
        self._load_cookies()

    # ---------------------------------------------------------------- cookie

    def _load_cookies(self) -> None:
        if not self.cookie_file.exists():
            raise AuthError(f"找不到 cookie 文件：{self.cookie_file}")
        text = self.cookie_file.read_text(encoding="utf-8", errors="ignore")
        if "Netscape HTTP Cookie File" in text[:400]:
            pairs = _load_netscape(self.cookie_file)
        else:
            pairs = _load_plain(text)
        if not pairs:
            raise AuthError(f"cookie 文件里没有可用的 cookie：{self.cookie_file}")
        for name, value, domain, path in pairs:
            self.http.cookies.set(name, value, domain=domain, path=path)

    # ---------------------------------------------------------------- request

    def _throttle(self) -> None:
        with self._lock:
            wait = self._last + self.min_interval - time.monotonic()
            if wait > 0:
                time.sleep(wait)
            self._last = time.monotonic()

    def request(self, method: str, url: str, *, retries: int = 2, **kw: Any) -> httpx.Response:
        last: object = None
        for attempt in range(retries + 1):
            self._throttle()
            try:
                resp = self.http.request(method, url, **kw)
            except httpx.HTTPError as exc:  # 网络层错误
                last = exc
                time.sleep(0.5 * (attempt + 1))
                continue
            if resp.status_code >= 500 and attempt < retries:
                last = f"HTTP {resp.status_code}"
                time.sleep(0.5 * (attempt + 1))
                continue
            return resp
        raise XxtError(f"请求失败：{url}（{last}）")

    def get_text(self, url: str, params: dict | None = None, referer: str | None = None) -> str:
        resp = self.request("GET", url, params=params, headers=_referer(referer))
        if resp.status_code >= 400:
            raise XxtError(f"HTTP {resp.status_code}：{url}")
        if not resp.encoding or resp.encoding.lower() == "ascii":
            resp.encoding = "utf-8"
        return resp.text

    def get_json(self, url: str, params: dict | None = None, referer: str | None = None) -> Any:
        resp = self.request("GET", url, params=params, headers=_referer(referer))
        if resp.status_code >= 400:
            raise XxtError(f"HTTP {resp.status_code}：{url}")
        try:
            return resp.json()
        except Exception as exc:  # noqa: BLE001
            raise XxtError(f"返回非 JSON：{url} -> {resp.text[:180]!r}") from exc

    def post_form(self, url: str, data: dict | None = None, referer: str | None = None) -> Any:
        resp = self.request("POST", url, data=data or {}, headers=_referer(referer))
        if resp.status_code >= 400:
            raise XxtError(f"HTTP {resp.status_code}：{url}")
        try:
            return resp.json()
        except Exception as exc:  # noqa: BLE001
            raise XxtError(f"返回非 JSON：{url} -> {resp.text[:180]!r}") from exc

    def close(self) -> None:
        self.http.close()

    def __enter__(self) -> "Client":
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()
