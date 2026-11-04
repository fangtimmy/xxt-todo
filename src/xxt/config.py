"""全局配置与路径。"""

from __future__ import annotations

import os
from pathlib import Path

APP = "xxt"

CONFIG_DIR = Path(os.environ.get("XXT_CONFIG_DIR") or (Path.home() / ".config" / APP))
CACHE_DIR = Path(os.environ.get("XXT_CACHE_DIR") or (Path.home() / ".cache" / APP))
COOKIE_FILE = Path(os.environ.get("XXT_COOKIE_FILE") or (CONFIG_DIR / "cookies.txt"))

# 手机版 H5 UA：部分接口对 UA 敏感，用桌面 UA 会拿到不同的页面。
USER_AGENT = (
    "Mozilla/5.0 (Linux; Android 14; Pixel 6) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36"
)

TIMEOUT = float(os.environ.get("XXT_TIMEOUT") or 20)
# 风控：全局最小请求间隔（秒）与并发数
MIN_INTERVAL = float(os.environ.get("XXT_MIN_INTERVAL") or 0.35)
CONCURRENCY = int(os.environ.get("XXT_CONCURRENCY") or 3)
